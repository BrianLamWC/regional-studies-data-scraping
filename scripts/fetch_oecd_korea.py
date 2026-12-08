"""Statistics Korea Economically Active Population Survey (경제활동인구조사), via the OECD Data Explorer.

The OECD republishes the survey's annual averages with the same figures as KOSIS (2024 employment: 28,576
thousand in both), through an SDMX API that needs no key. Three dataflows, 2001-2025:
  - DSD_LFS@DF_LFS_INDIC:      participation, employment and unemployment rates by sex x age (%)
  - DSD_LFS@DF_LFS:            employed persons by sex x age (thousands)
  - DSD_ALFS@DF_ALFS_EMP_ISIC: employed persons by ISIC Rev. 4 section and sex (thousands). Statistics Korea
                               switched to KSIC 10 (= ISIC Rev. 4) in 2013; 2004-2012 are back-cast and sum to
                               within about 1% of the total.
Writes the same three files as the Japan Labour Force Survey script, so the two stack: employment (#4),
participation and employment rates (#4b) and the unemployment rate (#5). Korea's survey counts people aged 15+.
"""
import io

import pandas as pd

from common import ISIC4, KOREA, MISMATCH, NEW_JOBS, RAW, SEX_CODES, get, save_tidy

API = "https://sdmx.oecd.org/public/rest/data/{flow}/{key}"
HEADERS = {"Accept": "application/vnd.sdmx.data+csv; charset=utf-8"}
START, END = 2001, 2025
# name: (dataflow, key with one dot per remaining dimension)
FLOWS = {
    "lfs_indic": ("OECD.ELS.SAE,DSD_LFS@DF_LFS_INDIC,", "KOR......."),
    "lfs_levels": ("OECD.ELS.SAE,DSD_LFS@DF_LFS,", "KOR........"),
    "alfs_isic": ("OECD.SDD.TPS,DSD_ALFS@DF_ALFS_EMP_ISIC,", "KOR........"),
}
RATES = {"LF_RATE": "Labour force participation rate", "EMP_RATIO": "Employment rate", "UNE_RATE": "Unemployment rate"}
SOURCE = "Statistics Korea, Economically Active Population Survey (via OECD {flow})"


def fetch(name: str) -> pd.DataFrame:
    """Return the dataflow as published, reusing data/raw/oecd/kor_<name>.csv if saved. Delete it to refresh."""
    path = RAW / "oecd" / f"kor_{name}.csv"
    if not path.exists():
        flow, key = FLOWS[name]
        text = get(API.format(flow=flow, key=key), headers=HEADERS,
                   params={"startPeriod": START, "endPeriod": END}).text
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    df = pd.read_csv(path)
    if "OBS_VALUE" not in df:
        raise RuntimeError(f"{path.name}: not SDMX data, delete it and rerun ({df.columns.tolist()[:3]})")
    return df


def age_label(code: str) -> str:
    """'Y15T19' -> '15-19', 'Y_GE65' -> '65+', '_T' -> '15+' (the survey's whole population)."""
    if code == "_T":
        return "15+"
    if code.startswith("Y_GE"):
        return code[4:] + "+"
    low, high = code[1:].split("T")
    return f"{low}-{high}"


def common_columns(df: pd.DataFrame, flow: str) -> pd.DataFrame:
    df = df.copy()
    df["sex"] = df["SEX"].map(SEX_CODES)
    df["period"] = df["TIME_PERIOD"].astype(int)
    df["value"] = df["OBS_VALUE"]
    df["source"] = SOURCE.format(flow=flow)
    return df


def rates() -> pd.DataFrame:
    df = common_columns(fetch("lfs_indic"), "DF_LFS_INDIC")
    df["indicator"] = df["MEASURE"].map(RATES)
    df["age"] = df["AGE"].map(age_label)
    df["unit"] = "%"
    df["sector"], df["sector_en"], df["level"] = "TOTAL", "All industries", 0
    return df


def employment() -> pd.DataFrame:
    by_age = common_columns(fetch("lfs_levels"), "DF_LFS")
    by_age = by_age[by_age["LABOUR_FORCE_STATUS"] == "EMP"]
    by_age["age"] = by_age["AGE"].map(age_label)
    by_age["sector"], by_age["sector_en"], by_age["level"] = "TOTAL", "All industries", 0

    by_sector = common_columns(fetch("alfs_isic"), "DF_ALFS_EMP_ISIC")
    by_sector = by_sector[(by_sector["UNIT_MEASURE"] == "PS") & (by_sector["WORKER_STATUS"] == "_T")
                          & (by_sector["AGE"] == "Y_GE15")]
    check_sections(by_sector)
    by_sector = by_sector[by_sector["ACTIVITY"].isin(ISIC4)]  # sections only; the total comes from DF_LFS
    by_sector["age"] = "15+"
    by_sector["sector"], by_sector["level"] = by_sector["ACTIVITY"], 1
    by_sector["sector_en"] = by_sector["ACTIVITY"].map(ISIC4)

    df = pd.concat([by_age, by_sector], ignore_index=True)
    df["indicator"], df["unit"] = "Employed persons", "thousand persons"
    if not (df["UNIT_MULT"] == 3).all():
        raise RuntimeError("expected employment in thousands (UNIT_MULT 3)")
    return df


def check_sections(df: pd.DataFrame) -> None:
    wide = df[df["sex"] == "Total"].pivot(index="period", columns="ACTIVITY", values="value")
    sections = wide[[c for c in wide.columns if c in ISIC4]].sum(axis=1, min_count=1).dropna()
    gap = (sections / wide.loc[sections.index, "ATU"] - 1).abs()
    if gap.max() > 0.015 or gap[gap.index >= 2013].max() > 0.001:
        raise RuntimeError(f"ISIC sections differ from the total by up to {gap.max():.2%}")


def check(df: pd.DataFrame) -> None:
    total = df[(df.indicator == "Employed persons") & (df.level == 0) & (df.age == "15+")]
    total = total.set_index(["sex", "period"])["value"]
    if abs(total[("Total", 2024)] - 28576) > 1:
        raise RuntimeError(f"2024 employment is {total[('Total', 2024)]:.0f} thousand, KOSIS publishes 28,576")
    gap = (total.xs("Male") + total.xs("Female")) / total.xs("Total") - 1
    if gap.abs().max() > 0.001:
        raise RuntimeError(f"men + women differ from the total by up to {gap.abs().max():.2%}")


def main() -> None:
    df = pd.concat([employment(), rates()], ignore_index=True)
    df["country"] = KOREA
    check(df)
    dupes = df.duplicated(["indicator", "sector", "sex", "age", "period"]).sum()
    if dupes:
        raise RuntimeError(f"{dupes} duplicate rows")
    df = df.sort_values(["indicator", "level", "sector", "sex", "age", "period"])
    outputs = {
        f"{NEW_JOBS}/oecd_korea_lfs_employment": ["Employed persons"],
        f"{NEW_JOBS}/oecd_korea_lfs_employment_rates": ["Labour force participation rate", "Employment rate"],
        f"{MISMATCH}/oecd_korea_lfs_unemployment_rate": ["Unemployment rate"],
    }
    if sorted(sum(outputs.values(), [])) != sorted(df.indicator.unique()):
        raise RuntimeError(f"indicators {sorted(df.indicator.unique())} don't match the output files")
    for name, indicators in outputs.items():
        save_tidy(df[df.indicator.isin(indicators)], name)


if __name__ == "__main__":
    main()
