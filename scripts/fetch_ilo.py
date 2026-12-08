"""ILO modelled estimates (ILOEST) for Japan, Korea and China, via the ILOSTAT API (no key).

The ILO harmonises national labour force surveys to common definitions (ISIC Rev. 4 sectors, ISCO-08 occupations,
ages 15+) and fills gaps with a model, so this is the one source where all three countries line up. The API only
serves the current edition, which is now Nov. 2026 (the Nov. 2025 edition has been replaced). China publishes little
survey detail, so its ILO figures are largely model-based; prefer NBS figures for China's headline levels.
Years after 2025 are ILO projections and are left out.
Writes employment (#4), participation, employment and NEET rates (#4b), and the unemployment rate (#5).
"""
import re

import pandas as pd

from common import COUNTRIES, ISIC4, MISMATCH, NEW_JOBS, RAW, SEX_CODES, get, save_tidy

API = "https://rplumber.ilo.org/data/indicator/"
EDITION = "Nov. 2026"
LAST_YEAR = 2025
# ILO id: (indicator, unit, output file)
INDICATORS = {
    "EMP_2EMP_SEX_AGE_NB_A": ("Employed persons", "thousand persons", NEW_JOBS),
    "EMP_2EMP_SEX_ECO_NB_A": ("Employed persons", "thousand persons", NEW_JOBS),
    "EMP_2EMP_SEX_OCU_NB_A": ("Employed persons by occupation", "thousand persons", NEW_JOBS),
    "EAP_2WAP_SEX_AGE_RT_A": ("Labour force participation rate", "%", "rates"),
    "EMP_2WAP_SEX_AGE_RT_A": ("Employment rate", "%", "rates"),
    "EIP_2EET_SEX_RT_A": ("NEET rate (youth 15-24 not in employment, education or training)", "%", "rates"),
    "UNE_2EAP_SEX_AGE_RT_A": ("Unemployment rate", "%", MISMATCH),
}
BROAD_SECTORS = {"ECO_SECTOR_AGR": "Agriculture", "ECO_SECTOR_IND": "Industry", "ECO_SECTOR_SER": "Services"}
ISCO08 = {
    "1": "Managers", "2": "Professionals", "3": "Technicians & associate professionals",
    "4": "Clerical support workers", "5": "Service & sales workers",
    "6": "Skilled agricultural, forestry & fishery workers", "7": "Craft & related trades workers",
    "8": "Plant & machine operators & assemblers", "9": "Elementary occupations", "0": "Armed forces",
    "X": "Not classified",
}


def fetch(ilo_id: str) -> pd.DataFrame:
    """Return the indicator for the three countries, reusing data/raw/ilo/<id>.csv if saved. Delete it to refresh."""
    path = RAW / "ilo" / f"{ilo_id}.csv"
    if not path.exists():
        text = get(API, params={"id": ilo_id, "ref_area": "+".join(COUNTRIES), "format": ".csv"}).text
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    df = pd.read_csv(path, dtype={"classif1": str, "classif2": str})
    if "obs_value" not in df:
        raise RuntimeError(f"{path.name}: not ILOSTAT data, delete it and rerun")
    return df[df["time"] <= LAST_YEAR]


def age_label(code: str) -> str | None:
    """'AGE_YTHADULT_Y15-24' -> '15-24', 'AGE_YTHADULT_YGE15' -> '15+'."""
    tail = code.rsplit("_", 1)[-1]
    if m := re.fullmatch(r"Y(\d+)-(\d+)", tail):
        return f"{m[1]}-{m[2]}"
    if m := re.fullmatch(r"YGE(\d+)", tail):
        return f"{m[1]}+"
    return None


def tidy(ilo_id: str) -> pd.DataFrame:
    indicator, unit, _ = INDICATORS[ilo_id]
    df = fetch(ilo_id)
    df = df.rename(columns={"ref_area": "country", "time": "period", "obs_value": "value"})
    df["sex"] = df["sex"].map(SEX_CODES)
    df["indicator"], df["unit"] = indicator, unit
    df["source"] = f"ILO modelled estimates, {EDITION} (ILOSTAT {ilo_id})"
    df["sector"], df["sector_en"], df["level"] = "TOTAL", "All industries", 0
    df["age"] = "15-24" if ilo_id.startswith("EIP_2EET") else "15+"
    classif = df.get("classif1", pd.Series("", index=df.index)).fillna("")

    if "_AGE_" in ilo_id:
        df["age"] = classif.map(age_label)
        if df["age"].isna().any():
            raise RuntimeError(f"{ilo_id}: unknown age groups {set(classif[df['age'].isna()])}")
        # 15+ and 15-24 appear under both the youth/adult and the aggregate age classifications: keep one copy.
        key = ["country", "sex", "age", "period"]
        if (df.groupby(key)["value"].nunique() > 1).any():
            raise RuntimeError(f"{ilo_id}: the two age classifications disagree")
        df = df.drop_duplicates(key)
    elif "_ECO_" in ilo_id:
        check_parts(df, classif, "ECO_ISIC4_", "ECO_ISIC4_TOTAL")
        section = classif.str.removeprefix("ECO_ISIC4_")
        sections = df[classif.str.startswith("ECO_ISIC4_") & section.isin(ISIC4)].assign(level=1)
        sections["sector"] = section[sections.index]
        sections["sector_en"] = sections["sector"].map(ISIC4)
        broad = df[classif.isin(BROAD_SECTORS) | (classif == "ECO_SECTOR_TOTAL")].copy()
        broad["indicator"] = "Employed persons by broad sector"
        broad["sector"] = classif[broad.index].str.removeprefix("ECO_SECTOR_")
        broad["sector_en"] = classif[broad.index].map(BROAD_SECTORS).fillna("All industries")
        broad["level"] = (broad["sector"] != "TOTAL").astype(int)
        df = pd.concat([sections, broad])  # the all-industries total comes from the by-age indicator
    elif "_OCU_" in ilo_id:
        check_parts(df, classif, "OCU_ISCO08_", "OCU_ISCO08_TOTAL")
        df = df[classif.str.startswith("OCU_ISCO08_")].copy()
        group = classif[df.index].str.removeprefix("OCU_ISCO08_")
        df["sector"] = group.where(group != "TOTAL", "TOTAL")
        df["sector_en"] = group.map(ISCO08).fillna("All occupations")
        df["level"] = (group != "TOTAL").astype(int)
    return df


def check_parts(df: pd.DataFrame, classif: pd.Series, prefix: str, total_code: str) -> None:
    """The sections or groups must add up to the indicator's own total."""
    parts = df[classif.str.startswith(prefix) & (classif != total_code)]
    total = df[classif == total_code].set_index(["country", "sex", "period"])["value"]
    gap = (parts.groupby(["country", "sex", "period"])["value"].sum() / total - 1).abs()
    if gap.max() > 0.005:
        raise RuntimeError(f"{prefix}: parts differ from the total by up to {gap.max():.2%}")


def main() -> None:
    frames = {}
    for ilo_id in INDICATORS:
        df = tidy(ilo_id)
        print(f"{ilo_id}: {len(df):,} rows, {df.period.min()}-{df.period.max()}, ages {sorted(df.age.unique())}")
        frames[ilo_id] = df
    df = pd.concat(frames.values(), ignore_index=True)
    key = ["country", "indicator", "sector", "sex", "age", "period"]
    dupes = df.duplicated(key, keep=False)
    if dupes.any():
        raise RuntimeError(f"{dupes.sum()} duplicate rows, e.g.\n{df[dupes].head()}")

    # Sections must add up to the by-age total too, or the two indicators aren't the same edition.
    total = df[(df.indicator == "Employed persons") & (df.level == 0) & (df.age == "15+")].set_index(["country", "sex", "period"])["value"]
    sections = df[(df.indicator == "Employed persons") & (df.level == 1)].groupby(["country", "sex", "period"])["value"].sum()
    gap = (sections / total - 1).abs().dropna()
    if gap.max() > 0.005:
        raise RuntimeError(f"ISIC sections differ from the by-age total by up to {gap.max():.2%}")

    df = df.sort_values(["country", "indicator", "level", "sector", "sex", "age", "period"])
    files = {NEW_JOBS: f"{NEW_JOBS}/ilo_employment", "rates": f"{NEW_JOBS}/ilo_employment_rates",
             MISMATCH: f"{MISMATCH}/ilo_unemployment_rate"}
    output = df["source"].str.extract(r"ILOSTAT (\w+)\)")[0].map(lambda i: INDICATORS[i][2])
    for key, name in files.items():
        save_tidy(df[output == key], name)


if __name__ == "__main__":
    main()
