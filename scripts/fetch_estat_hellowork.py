"""MHLW Employment Referrals (一般職業紹介状況, Hello Work): job openings and openings-to-applicants ratio by occupation.

These tables are Excel files in the e-Stat file catalogue, not in the e-Stat database, so the script finds the
newest files with the getDataCatalog API (needs ESTAT_APP_ID in .env) and downloads them. There are three
occupation classifications:
  - 2001-2012: 1999 MHLW occupation classification (final file, .xls; it gives calendar-year totals, which are
               divided by 12 to match the monthly averages of the later files)
  - 2013-2022: 2011 MHLW occupation classification (final file, no longer updated)
  - 2023 on:   Japan Standard Occupational Classification (file replaced every month)
The 2011 and current files list rows in the same order, so old rows take the current labels (asserted below), but
treat 2022 -> 2023 as a classification break. The 1999 groups are different, so they keep their own labels and only
the all-occupations total (職業計) runs through from 2001. Annual figures are averages of monthly values, regular jobs
including part-time (パート含む常用). Hello Work listings only: private job sites are not counted.
"""
import re
import unicodedata
from urllib.parse import parse_qs, urlparse

import pandas as pd
from dotenv import dotenv_values

from common import JAPAN, MISMATCH, RAW, ROOT, download, get, save_tidy

CATALOG = "https://api.e-stat.go.jp/rest/3.0/app/json/getDataCatalog"
STATS_CODE = "00450222"
# classification label -> start of the resource name in the e-Stat catalogue (found by searching 職業別)
FILES = {
    "2011 MHLW occupation classification": "長期時系列表_21_職業別労働市場関係指標（実数）（平成23年改定）",
    "current occupation classification": "長期時系列表_21_職業別労働市場関係指標（実数）（平成21年改定）（令和4年4月～）",
}
# 2001-2012 file. Its sheets give calendar-year totals (13年計 = 2001), counts summed over 12 months.
OLD_FILES = {"1999 MHLW occupation classification": "長期時系列表_11-2_職業別労働市場関係指標（実数）（平成11年改訂）"}
OLD_SHEETS = {  # sheet-name fragment (regular jobs incl. part-time) -> indicator in SHEETS
    "(有効求人倍率)(常用（含パート））": "Active openings-to-applicants ratio",
    "(新規求人)(常用（含パート））": "New job openings",
    "(有効求人)(常用（含パート））": "Active job openings",
    "(有効求職)(常用（含パート））": "Active job applicants",
}
OLD_MAJOR_EN = {
    "職業計": "All occupations",
    "専門的・技術的職業": "Professional & technical",
    "管理的職業": "Managers",
    "事務的職業": "Clerical",
    "販売の職業": "Sales",
    "サービスの職業": "Service",
    "保安の職業": "Security",
    "農林漁業の職業": "Agriculture, forestry & fishing",
    "運輸・通信の職業": "Transport & communication",
    "生産工程・労務の職業": "Production & labouring",
    "分類不能の職業": "Unclassifiable",
}
OLD_MINOR_EN = {
    "保健師、助産師、看護師": "Nurses & midwives",
    "社会福祉専門の職業": "Social welfare professionals",
    "家庭生活支援サービスの職業": "Domestic & home-help services",
    "自動車運転の職業": "Motor vehicle drivers",
    "飲食物調理の職業": "Cooks",
    "接客・給仕の職業": "Waiting & serving staff",
    "建築・土木・測量技術者": "Architects & civil engineers",
}
# sheet-name fragment -> (indicator, unit)
SHEETS = {
    "有効求人倍率（パート含む常用）": ("Active openings-to-applicants ratio", "openings per applicant (annual average)"),
    "新規求人（パート含む常用）": ("New job openings", "openings per month (annual average)"),
    "有効求人（パート含む常用）": ("Active job openings", "openings (annual average of monthly counts)"),
    "有効求職（パート含む常用）": ("Active job applicants", "applicants (annual average of monthly counts)"),
}
# National headline ratio since 1963, long-run table 3 (found by searching 有効求人倍率). It counts all general jobs
# (一般: regular plus temporary and seasonal), so it runs above the occupation tables' regular-jobs (常用) total.
NATIONAL = {"national openings-to-applicants ratio": "長期時系列表_3_有効求人倍率（実数、季節調整値）"}
NATIONAL_SHEET = "第３表ー１（パート含む）"
MAJOR_EN = {
    "職業計": "All occupations",
    "管理的職業従事者": "Managers",
    "専門的・技術的職業従事者": "Professional & technical",
    "事務従事者": "Clerical",
    "販売従事者": "Sales",
    "サービス職業従事者": "Service",
    "保安職業従事者": "Security",
    "農林漁業従事者": "Agriculture, forestry & fishing",
    "生産工程従事者": "Production process",
    "輸送・機械運転従事者": "Transport & machine operation",
    "建設・採掘従事者": "Construction & mining",
    "運搬・清掃・包装等従事者": "Carrying, cleaning & packaging",
    "分類不能の職業": "Unclassifiable",
    "介護関係職種": "Care-related occupations",  # cross-cutting aggregate defined in the tables' note 2
}
MINOR_EN = {
    "介護サービス職業従事者": "Care service workers",
    "保健師,助産師,看護師": "Nurses & midwives",
    "社会福祉専門職業従事者": "Social welfare professionals",
    "自動車運転従事者": "Motor vehicle drivers",
    "飲食物調理従事者": "Cooks",
    "接客・給仕職業従事者": "Waiting & serving staff",
    "建設躯体工事従事者": "Construction framework workers",
    "土木作業従事者": "Civil engineering workers",
    "建築・土木・測量技術者": "Architects & civil engineers",
}


def clean(text) -> str:
    text = re.sub(r"\s", "", unicodedata.normalize("NFKC", str(text)))
    return re.sub(r"\(注\d+\)$", "", text)


def as_list(x):
    return x if isinstance(x, list) else [x]


def text(x) -> str:
    return x.get("$", "") if isinstance(x, dict) else ("" if x is None else str(x))


def find_files(app_id: str, search_word: str, files: dict[str, str]) -> dict[str, str]:
    """Return {label: download URL}, taking the newest upload when a name matches more than once."""
    found: dict[str, tuple[int, str]] = {}
    start = 1
    while start:
        params = {"appId": app_id, "statsCode": STATS_CODE, "searchWord": search_word, "startPosition": start}
        data = get(CATALOG, params=params).json()["GET_DATA_CATALOG"]
        if data["RESULT"]["STATUS"] != 0:
            raise RuntimeError(f"e-Stat catalogue error {data['RESULT']['STATUS']}: {data['RESULT']['ERROR_MSG']}")
        for dataset in as_list(data["DATA_CATALOG_LIST_INF"]["DATA_CATALOG_INF"]):
            for resource in as_list(dataset["RESOURCES"]["RESOURCE"]):
                name = text(resource["TITLE"].get("NAME"))
                for label, prefix in files.items():
                    if name.startswith(prefix):
                        stat_id = int(parse_qs(urlparse(resource["URL"]).query)["statInfId"][0])
                        if stat_id > found.get(label, (0, ""))[0]:
                            found[label] = (stat_id, resource["URL"])
        start = data["DATA_CATALOG_LIST_INF"].get("RESULT_INF", {}).get("NEXT_KEY")
    missing = set(files) - set(found)
    if missing:
        raise RuntimeError(f"e-Stat catalogue has no file for: {missing}")
    return {label: url for label, (_, url) in found.items()}


def fetch(url: str, kind: str):
    """Download once, naming the file .xls or .xlsx by its content (the catalogue URL doesn't say)."""
    stat_id = parse_qs(urlparse(url).query)["statInfId"][0]
    stem = RAW / "estat" / f"hellowork_{kind}_{stat_id}"
    cached = [p for p in (stem.with_suffix(".xlsx"), stem.with_suffix(".xls")) if p.exists()]
    if cached:
        path = cached[0]
    else:
        part = download(url, stem.with_suffix(".download"))
        path = part.rename(stem.with_suffix(".xls" if part.read_bytes()[:4] == b"\xd0\xcf\x11\xe0" else ".xlsx"))
    print(f"  {path.name}")
    return path


def parse_old(path) -> list[dict]:
    """Rows from the 1999-classification file: calendar years 2001-2012, counts as monthly averages."""
    book = pd.ExcelFile(path)
    units = dict(SHEETS.values())
    rows = []
    for fragment, indicator in OLD_SHEETS.items():
        sheet = next(s for s in book.sheet_names if s.startswith("第11表-1") and fragment in s)
        df = pd.read_excel(book, sheet_name=sheet, header=None)
        annual = {c: 1988 + int(m.group(1)) for c in df.columns
                  if (m := re.fullmatch(r"(\d+)年計", str(df.iat[2, c]).strip()))}  # 平成13年 = 2001
        parent = None
        for i in range(3, len(df)):
            raw = df.iat[i, 0]
            if pd.isna(raw):
                continue
            label = clean(raw)
            if label == "職業計":
                level, sector, sector_en = 0, label, OLD_MAJOR_EN[label]
            elif not str(raw)[0].isspace():
                if label not in OLD_MAJOR_EN:
                    raise RuntimeError(f"{path.name} {sheet}: unknown major group {label}")
                parent = (label, f"{OLD_MAJOR_EN[label]} (1999 classification)")
                level, (sector, sector_en) = 1, parent
            else:
                level = 2
                sector = f"{parent[0]}/{label}"
                sector_en = f"{parent[1]}/{OLD_MINOR_EN.get(label, '')}".rstrip("/")
            for c, year in annual.items():
                value = pd.to_numeric(df.iat[i, c], errors="coerce")
                if pd.notna(value):
                    value = value if "ratio" in indicator else value / 12
                    rows.append({"source": "MHLW Employment Referrals (Hello Work), 1999 MHLW occupation classification",
                                 "indicator": indicator, "unit": units[indicator], "sector": sector,
                                 "sector_en": sector_en, "level": level, "period": year, "value": float(value)})
    found = {r["sector"] for r in rows if r["level"] == 1}
    if found != set(OLD_MAJOR_EN) - {"職業計"}:
        raise RuntimeError(f"{path.name}: major groups changed, missing {set(OLD_MAJOR_EN) - {'職業計'} - found}")
    return rows


def parse_national(path) -> list[dict]:
    """Annual average of the headline openings-to-applicants ratio (unadjusted), one row per year."""
    df = pd.read_excel(path, sheet_name=NATIONAL_SHEET, header=None)
    header = next(i for i in range(10) if clean(df.iat[i, 0]) == "西暦")
    annual = [c for c in df.columns if clean(df.iat[header, c]) == "年平均" and clean(df.iat[header - 1, c]) == "実数"]
    if len(annual) != 1:
        raise RuntimeError(f"{path.name}: expected one unadjusted 年平均 column, found {len(annual)}")
    rows = []
    for i in range(header + 1, len(df)):
        year = re.fullmatch(r"(\d{4})年", clean(df.iat[i, 0]))
        value = pd.to_numeric(df.iat[i, annual[0]], errors="coerce")
        if year and pd.notna(value):
            rows.append({"source": "MHLW Employment Referrals (Hello Work), long-run table 3",
                         "indicator": "Active openings-to-applicants ratio, all general jobs",
                         "unit": "openings per applicant (annual average)", "sector": "一般職業紹介計",
                         "sector_en": "All general jobs (incl. temporary & seasonal)", "level": 0,
                         "period": int(year.group(1)), "value": float(value)})
    return rows


def parse(path) -> dict[str, list[tuple[str, dict[int, float]]]]:
    """Return {indicator: [(occupation label, {year: value}), ...]} in sheet row order."""
    book = pd.ExcelFile(path)
    out = {}
    for fragment, (indicator, _) in SHEETS.items():
        sheet = next(s for s in book.sheet_names if fragment in s)
        df = pd.read_excel(book, sheet_name=sheet, header=None)
        annual = [c for c in df.columns[1:]
                  if isinstance(df.iat[1, c], str) and re.fullmatch(r"\d{4}年", df.iat[1, c].strip()) and pd.isna(df.iat[3, c])]
        rows = []
        for i in range(5, len(df)):
            label = df.iat[i, 0]
            if pd.isna(label) or clean(label).startswith("(注"):
                continue
            values = {int(df.iat[1, c].strip()[:4]): float(df.iat[i, c]) for c in annual if pd.notna(df.iat[i, c])}
            rows.append((clean(label), values))
        out[indicator] = rows
    return out


def main() -> None:
    app_id = dotenv_values(ROOT / ".env").get("ESTAT_APP_ID")
    if not app_id:
        raise SystemExit("Set ESTAT_APP_ID in .env (free app ID from e-stat.go.jp)")
    parsed = {label: parse(fetch(url, "occupation")) for label, url in find_files(app_id, "職業別", FILES).items()}
    national = [parse_national(fetch(url, "national")) for url in find_files(app_id, "有効求人倍率", NATIONAL).values()][0]
    oldest = [parse_old(fetch(url, "occupation")) for url in find_files(app_id, "職業別", OLD_FILES).values()][0]

    old, new = parsed["2011 MHLW occupation classification"], parsed["current occupation classification"]
    rows = []
    for indicator, unit in SHEETS.values():
        new_rows, old_rows = new[indicator], old[indicator]
        if len(new_rows) != len(old_rows) or new_rows[0][0] != old_rows[0][0] or not old_rows[-1][0].startswith("介護関係職種"):
            raise RuntimeError(f"{indicator}: the two classifications no longer line up row by row; map them by hand")
        parent = None
        for (label, new_values), (_, old_values) in zip(new_rows, old_rows):
            if label in MAJOR_EN:
                level = 0 if label == "職業計" else 1
                sector, sector_en = label, MAJOR_EN[label]
                if label != "介護関係職種":
                    parent = (label, MAJOR_EN[label])
            else:
                level = 2
                sector, sector_en = f"{parent[0]}/{label}", f"{parent[1]}/{MINOR_EN.get(label, '')}".rstrip("/")
            for classification, values in [("2011 MHLW occupation classification", old_values),
                                           ("current occupation classification", new_values)]:
                for year, value in values.items():
                    rows.append({"source": f"MHLW Employment Referrals (Hello Work), {classification}",
                                 "indicator": indicator, "unit": unit, "sector": sector, "sector_en": sector_en,
                                 "level": level, "period": year, "value": value})
    df = pd.DataFrame(rows + national + oldest)
    dupes = df.duplicated(["indicator", "sector", "period"]).sum()
    if dupes:
        raise RuntimeError(f"{dupes} years appear in more than one classification file")
    # The 1999 file's ratio must match its own openings / applicants (the /12 cancels out).
    total = df[(df.sector == "職業計") & df.source.str.contains("1999")].pivot(index="period", columns="indicator", values="value")
    gap = (total["Active job openings"] / total["Active job applicants"] - total["Active openings-to-applicants ratio"]).abs()
    if gap.max() > 0.006:
        raise RuntimeError(f"1999-classification ratio differs from openings / applicants by up to {gap.max():.3f}")
    df["country"] = JAPAN
    save_tidy(df, f"{MISMATCH}/estat_hellowork_by_occupation")


if __name__ == "__main__":
    main()
