"""MIC Labour Force Survey (労働力調査): employment by industry, sex and age, and labour-market rates by sex and age.

Both tables are in the e-Stat database, so the script reads them with the getStatsData API (needs ESTAT_APP_ID in
.env). The survey's own Excel tables stopped with the October 2025 release.
  - 0003007108 年齢階級，産業別就業者数: employed persons, annual from 2007, 12th/13th industry classification.
    2015-2021 are back-revised to the 2020-census population benchmark, so 2015 on is one consistent series.
    2011 is missing (Iwate, Miyagi and Fukushima were not surveyed after the earthquake). The 2024 industry
    classification starts with January 2026 data, so a 2026 annual figure will need bridging.
  - 0002060048 農林業・非農林業，従業上の地位，年齢階級別就業者数: employed persons by sex and age (all industries,
    all employment statuses), annual from 1953. It replaces the all-industries rows of 0003007108 (the script checks
    that both tables agree where they overlap), so the total runs from 1953 with finer age bands such as 75+.
  - 0002060049 年齢階級別労働力人口比率，就業率及び完全失業率: participation, employment and unemployment rates
    by sex and age, annual from 1953.
Industry detail before 2007 uses the 10th/11th industry classifications (table 0002060057), which don't map onto
today's sections, so it is left out: use the ILO's harmonised ISIC series (fetch_ilo.py) for longer sector trends.
Writes three CSVs: employment (data/processed/4_new_jobs/estat_lfs_employment.csv, analysis #4), participation and
employment rates (4_new_jobs/estat_lfs_employment_rates.csv, #4b) and the unemployment rate
(5_mismatch/estat_lfs_unemployment_rate.csv, #5).
Values are as published: employed persons in units of 10,000 (万人), rates in %. Cells shown as "…", "-", "***"
or "*" have no value and are dropped; "0" means fewer than 5,000 and is kept as 0.
"""
import re
import unicodedata

import pandas as pd
from dotenv import dotenv_values

from common import JAPAN, MISMATCH, NEW_JOBS, RAW, ROOT, get, save_tidy

API = "https://api.e-stat.go.jp/rest/3.0/app/json"
EMPLOYMENT = "0003007108"
LONG_RUN = "0002060048"
RATES = "0002060049"
# The 20 JSIC sections (大分類) by their code in 0003007108. The table nests 漁業 ... 分類不能 under the aggregate
# 非農林業 (code 04), which is dropped; 農業，林業 (01) sits at the top level beside it.
SECTIONS = ["01", "05", "08", "09", "10", "35", "36", "42", "51", "58",
            "59", "62", "67", "71", "75", "78", "82", "85", "95", "98"]
NON_AGRICULTURE = "04"
SEX_EN = {"総数": "Total", "男": "Male", "女": "Female"}
STATUS_EN = {"労働力人口": "Labour force participation rate", "就業": "Employment rate", "完全失業者": "Unemployment rate"}
UNIT_EN = {"万人": "10,000 persons", "％": "%", "%": "%"}


def as_list(x):
    return x if isinstance(x, list) else [x]


def call(method: str, params: dict) -> dict:
    data = get(f"{API}/{method}", params=params).json()
    body = next(iter(data.values()))
    if body["RESULT"]["STATUS"] != 0:
        raise RuntimeError(f"e-Stat {method} error {body['RESULT']['STATUS']}: {body['RESULT']['ERROR_MSG']}")
    return body


def classes(app_id: str, table: str) -> pd.DataFrame:
    """Return one row per class item: dimension, code, Japanese and English name, in table order."""
    path = RAW / "estat" / f"lfs_{table}_classes.csv"
    if path.exists():
        return pd.read_csv(path, dtype=str)
    names = {}
    for lang in ("J", "E"):
        meta = call("getMetaInfo", {"appId": app_id, "statsDataId": table, "lang": lang})["METADATA_INF"]
        for obj in as_list(meta["CLASS_INF"]["CLASS_OBJ"]):
            for item in as_list(obj["CLASS"]):
                names.setdefault((obj["@id"], item["@code"]), {})[lang] = item["@name"]
    df = pd.DataFrame([{"dimension": dim, "code": code, "name": n["J"], "name_en": n.get("E", "")}
                       for (dim, code), n in names.items()])
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return df


def values(app_id: str, table: str) -> pd.DataFrame:
    """Return every cell of the table as published (codes, unit and the value string), following NEXT_KEY."""
    path = RAW / "estat" / f"lfs_{table}.csv"
    if path.exists():
        return pd.read_csv(path, dtype=str)
    rows, start = [], 1
    while start:
        body = call("getStatsData", {"appId": app_id, "statsDataId": table, "startPosition": start, "metaGetFlg": "N"})
        rows += as_list(body["STATISTICAL_DATA"]["DATA_INF"]["VALUE"])
        start = body["STATISTICAL_DATA"]["RESULT_INF"].get("NEXT_KEY")
    df = pd.DataFrame(rows).rename(columns=lambda c: "value" if c == "$" else c.lstrip("@"))
    df.to_csv(path, index=False)
    return df


def age_label(name: str) -> str:
    """'15～19歳' -> '15-19', '70歳以上' -> '70+', '18・19歳' -> '18-19'."""
    name = unicodedata.normalize("NFKC", name).replace("歳", "")
    if name.endswith("以上"):
        return name[:-2] + "+"
    return re.sub(r"[~〜・]", "-", name)


def tidy(app_id: str, table: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (cells with numeric values, years and name / English-name columns per dimension, class list)."""
    df = values(app_id, table)
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["value"])
    df["period"] = df["time"].str[:4].astype(int)
    df["unit"] = df["unit"].map(lambda u: UNIT_EN.get(u, u))
    names = classes(app_id, table)
    for dim, group in names.groupby("dimension"):
        if dim in df:
            df[f"{dim}_name"] = df[dim].map(dict(zip(group["code"], group["name"])))
            df[f"{dim}_en"] = df[dim].map(dict(zip(group["code"], group["name_en"])))
    return df, names


def employment(app_id: str) -> pd.DataFrame:
    df, names = tidy(app_id, EMPLOYMENT)
    industries = names[names["dimension"] == "cat01"].sort_values("code")
    sector, section = {}, None
    for code, name, name_en in industries[["code", "name", "name_en"]].itertuples(index=False):
        if code == "00":
            sector[code] = (name, name_en, 0)
        elif code == NON_AGRICULTURE:
            continue
        elif code in SECTIONS:
            section = (name, name_en)
            sector[code] = (name, name_en, 1)
        else:
            sector[code] = (f"{section[0]}/{name}", f"{section[1]}/{name_en}", 2)
    missing = set(SECTIONS) - set(sector)
    if missing:
        raise RuntimeError(f"{EMPLOYMENT}: industry codes changed, sections {missing} not found")
    df = df[df["cat01"].isin(sector)].copy()
    df["sector"], df["sector_en"], df["level"] = zip(*df["cat01"].map(sector))
    df["sex"] = df["cat02_name"].map(SEX_EN)
    df["age"] = df["cat03_name"].map(age_label)
    df["indicator"] = "Employed persons"
    df["source"] = f"MIC Labour Force Survey, basic tabulation (e-Stat table {EMPLOYMENT})"
    check_employment(df)
    return with_long_run_total(app_id, df)


def with_long_run_total(app_id: str, df: pd.DataFrame) -> pd.DataFrame:
    """Swap the all-industries rows for table 0002060048, which has the same figures back to 1953."""
    long, _ = tidy(app_id, LONG_RUN)
    long = long[(long["cat01"] == "000") & (long["cat03"] == "00")].copy()  # all industries, all statuses
    long["sex"] = long["cat02_name"].map(SEX_EN)
    long["age"] = long["cat04_name"].map(age_label)
    total = df[df["level"] == 0]
    both = total.merge(long, on=["sex", "age", "period"], how="left", suffixes=("", "_long"))
    if both["value_long"].isna().any() or (both["value"] - both["value_long"]).abs().max() > 0:
        bad = both[both["value_long"].isna() | (both["value"] != both["value_long"])]
        raise RuntimeError(f"{LONG_RUN} and {EMPLOYMENT} disagree on the all-industries total, e.g.\n{bad.head()}")
    first = total.iloc[0]
    long["sector"], long["sector_en"], long["level"] = first["sector"], first["sector_en"], 0
    long["indicator"] = "Employed persons"
    long["source"] = f"MIC Labour Force Survey, basic tabulation (e-Stat table {LONG_RUN})"
    return pd.concat([df[df["level"] != 0], long], ignore_index=True)


def check_employment(df: pd.DataFrame) -> None:
    all_ages = df[df["age"] == "15+"]
    total = all_ages[all_ages["level"] == 0].set_index(["sex", "period"])["value"]
    sections = all_ages[all_ages["level"] == 1].groupby(["sex", "period"])["value"].sum()
    gap = (sections / total - 1).abs()
    if gap.max() > 0.005:
        raise RuntimeError(f"{EMPLOYMENT}: sections differ from the total by up to {gap.max():.2%}")
    by_sex = total.unstack("sex")
    gap = (by_sex["Male"] + by_sex["Female"]) / by_sex["Total"] - 1
    if gap.abs().max() > 0.005:
        raise RuntimeError(f"{EMPLOYMENT}: men + women differ from the total by up to {gap.abs().max():.2%}")
    if total[("Total", 2025)] != 6828:
        raise RuntimeError(f"{EMPLOYMENT}: 2025 employment is {total[('Total', 2025)]}, expected 6,828 (10,000s)")


def rates(app_id: str) -> pd.DataFrame:
    df, _ = tidy(app_id, RATES)
    df["indicator"] = df["cat03_name"].map(STATUS_EN)
    if df["indicator"].isna().any():
        raise RuntimeError(f"{RATES}: unknown labour-force status {set(df.loc[df['indicator'].isna(), 'cat03_name'])}")
    df["sector"], df["sector_en"], df["level"] = df["cat01_name"], df["cat01_en"], 0
    df["sex"] = df["cat02_name"].map(SEX_EN)
    df["age"] = df["cat04_name"].map(age_label)
    df["source"] = f"MIC Labour Force Survey, basic tabulation (e-Stat table {RATES})"
    return df


def main() -> None:
    app_id = dotenv_values(ROOT / ".env").get("ESTAT_APP_ID")
    if not app_id:
        raise SystemExit("Set ESTAT_APP_ID in .env (free app ID from e-stat.go.jp)")
    df = pd.concat([employment(app_id), rates(app_id)], ignore_index=True)
    df["country"] = JAPAN
    dupes = df.duplicated(["indicator", "sector", "sex", "age", "period"]).sum()
    if dupes:
        raise RuntimeError(f"{dupes} duplicate rows")
    df = df.sort_values(["indicator", "level", "sector", "sex", "age", "period"])
    # One file per analysis: employment (#4), employment rates (#4b), unemployment rate (#5).
    outputs = {
        f"{NEW_JOBS}/estat_lfs_employment": ["Employed persons"],
        f"{NEW_JOBS}/estat_lfs_employment_rates": ["Labour force participation rate", "Employment rate"],
        f"{MISMATCH}/estat_lfs_unemployment_rate": ["Unemployment rate"],
    }
    if sorted(sum(outputs.values(), [])) != sorted(df.indicator.unique()):
        raise RuntimeError(f"indicators {sorted(df.indicator.unique())} don't match the output files")
    for name, indicators in outputs.items():
        save_tidy(df[df.indicator.isin(indicators)], name)


if __name__ == "__main__":
    main()
