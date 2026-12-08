"""The group's China data sheet: figures no script can fetch, and a check of the rest against the official tables.

A group member compiled the Data_China sheet of the Subgroup 2 workbook from NBS tables and press reports, and
exported it to data/raw/group_sheet/data_china.csv. Each block of the sheet names its source. This script:
  - writes the blocks that only the sheet has:
      5_mismatch/china_youth_unemployment.csv: urban unemployment rate of 16-24-year-olds not in school, monthly from
        Dec 2023 (NBS changed the definition then, so earlier figures don't compare). NBS posts it only on its data
        portal, which blocks scripts, so each month was taken from press reports of the NBS release: the source
        column names the outlet.
      5_mismatch/china_zhaopin_competition.csv: CVs submitted per opening on Zhaopin, Jan-Oct 2025, by occupation and
        city tier. From press coverage of the Zhaopin x CASS 2025 report; the full report isn't public.
      5_mismatch/china_shortage_rankings.csv: the national (MOHRSS, 2022 Q4) and Beijing (2025 Q4) lists of the 100
        occupations most short of workers: counts by occupation category, and the top 10 of each.
  - checks the blocks that repeat official tables against this repo's outputs, so run fetch_nbs_yearbook.py and
    fetch_nbs_census.py first: employment by stratum 2015-2025, 2020 census employment by age and sex, and the
    census employment rates recomputed from the sheet's population tables.
These are estimates and press-reported figures, not survey tables: label them so on slides.
"""
import csv
import re

import pandas as pd

from common import CHINA, MISMATCH, NEW_JOBS, PROCESSED, RAW, save_tidy

SHEET = RAW / "group_sheet" / "data_china.csv"
YOUTH = "Urban surveyed unemployment rate, ages 16-24 excluding students"
SOURCE_YOUTH = "NBS monthly unemployment rate by age group (分年龄组失业率), as reported in the press: {}"
SOURCE_ZHAOPIN = ("Zhaopin and CASS Institute of Population and Labor Economics, 2025 Human Resources Market Trend "
                  "Analysis Report (Jan-Oct 2025 platform data), as reported by laborinfocn2.com, tidenews.com.cn and "
                  "Caixin; the full report is not public")
SOURCE_NATIONAL_CATEGORIES = ("MOHRSS, 2022 Q4 ranking of the 100 occupations most short of workers, "
                              "as reported by Xinhua, 20 Jan 2023")
SOURCE_NATIONAL_TOP10 = ("MOHRSS, 2022 Q4 ranking of the 100 occupations most short of workers, top 10 as reported by "
                         "Liberty Times (news.ltn.com.tw), 19 Jan 2023, citing Chinese media")
SOURCE_BEIJING = ("Beijing Municipal HRSS Bureau, Q4 2025 public employment service market analysis (Apr 2026), "
                  "tables 1-2, as given in the group's data sheet (the PDF refuses scripted downloads)")
LISTS = {  # list name in the sheet -> (indicator, period, source)
    "National 2022 Q4 (MOHRSS 100 most short)":
        ("Occupations among the 100 most short of workers, by category (national, MOHRSS)", "2022Q4",
         SOURCE_NATIONAL_CATEGORIES),
    "Beijing 2025 Q4 (100 most short)":
        ("Occupations among the 100 most short of workers, by category (Beijing)", "2025Q4", SOURCE_BEIJING),
    "Beijing 2025 Q4 (100 most sought by jobseekers)":
        ("Occupations among the 100 most sought by jobseekers, by category (Beijing)", "2025Q4", SOURCE_BEIJING),
    "National 2022 Q4":
        ("Rank among the 100 occupations most short of workers (national, MOHRSS)", "2022Q4", SOURCE_NATIONAL_TOP10),
    "Beijing 2025 Q4":
        ("Rank among the 100 occupations most short of workers (Beijing)", "2025Q4", SOURCE_BEIJING),
}
CATEGORIES = {  # national occupation classification major groups (职业分类大典)
    "Production and manufacturing workers": "生产制造及有关人员",
    "Social production and life services": "社会生产服务和生活服务人员",
    "Professional and technical": "专业技术人员",
    "Professional and technical and other": "专业技术人员及其他",
    "Other (clerks etc.)": "其他",
    "Other": "其他",
}
SEX = {"Both": "Total", "Men": "Male", "Women": "Female"}


def blocks() -> dict[str, list[list[str]]]:
    """Split the sheet into blocks: a title row, then rows up to the next blank row."""
    with open(SHEET, encoding="utf-8-sig", newline="") as f:
        rows = [[c.strip() for c in r] for r in csv.reader(f)]
    out, title = {}, None
    for r in rows:
        if not any(r):
            title = None
        elif title is None:
            title = r[0]
            out[title] = []
        else:
            out[title].append(r)
    return out


def table(sheet: dict, prefix: str) -> pd.DataFrame:
    """The block whose title starts with prefix, as a frame: header row, then data rows (no Source/Check rows)."""
    found = [rows for title, rows in sheet.items() if title.replace("–", "-").startswith(prefix)]
    if len(found) != 1:
        raise RuntimeError(f"sheet: expected one block titled {prefix!r}..., found {len(found)}")
    rows = found[0]
    header = [h.replace("–", "-") for h in rows[0] if h]
    body = [r[:len(header)] for r in rows[1:] if not re.match(r"(Source|Check)", r[0])]
    return pd.DataFrame(body, columns=header)


def num(text: str) -> float:
    return float(text.replace(",", "").rstrip("%"))


def processed(name: str) -> pd.DataFrame:
    path = PROCESSED / f"{name}.csv"
    if not path.exists():
        raise SystemExit(f"{path} not found: run the fetch script that writes it first")
    return pd.read_csv(path)


def fail_if(differences: pd.Series, what: str, tolerance: float = 0) -> None:
    worst = differences.abs()
    if worst.isna().any() or (worst > tolerance).any():
        raise RuntimeError(f"sheet vs repo: {what} differ: {differences[worst.isna() | (worst > tolerance)].to_dict()}")


def check(sheet: dict) -> None:
    # Employment by stratum, 2015-2025
    strata = table(sheet, "Employed persons by sector").set_index("Year")
    names = {"Total": "合计", "Primary (agriculture)": "第一产业", "Secondary (industry)": "第二产业",
             "Tertiary (services)": "第三产业"}
    ours = processed(f"{NEW_JOBS}/nbs_china_employment").query("indicator == 'Employed persons, year-end'")
    ours = ours.set_index(["sector", "period"])["value"]
    fail_if(pd.Series({(names[c], int(y)): num(v) - ours.get((names[c], int(y)), float("nan"))
                       for c in names for y, v in strata[c].items()}), "employment by stratum")

    # 2020 census: employed by age and sex
    employed = table(sheet, "2020 census long form, table 4-1").set_index("Sex")
    census = processed(f"{NEW_JOBS}/nbs_china_census_employment").query("level == 0 and period == 2020")
    census = census.set_index(["sex", "age"])["value"]
    employed.columns = ["16+" if c == "Total" else c for c in employed.columns]
    employed = pd.Series({(SEX[s], a): num(v) for s, r in employed.iterrows() for a, v in r.items()})
    fail_if(employed - census.reindex(employed.index), "2020 census employed persons")

    # Employment rates recomputed from the sheet's population tables
    rates = processed(f"{NEW_JOBS}/nbs_china_census_employment_rates").set_index(["indicator", "period", "sex", "age"])
    pop = table(sheet, "2020 census long form, table 1-4").set_index("Age group")
    pop = pop.rename(index=lambda a: a.replace("–", "-"))
    pop = {sex: pop[col].map(num) for sex, col in [("Total", "Both sexes"), ("Male", "Men"), ("Female", "Women")]}
    for sex, p in pop.items():
        groups = {"16-19": p["15-19"] - p["Age 15 (single year)"],
                  "75+": p[["75-79", "80-84", "85-89", "90-94", "95-99", "100+"]].sum(),
                  "16+": p["Total"] - p[["0-4", "5-9", "10-14", "Age 15 (single year)"]].sum()}
        for age in employed[sex].index:
            rate = employed[(sex, age)] / groups.get(age, p.get(age, float("nan"))) * 100
            fail_if(pd.Series({(sex, age): rate - rates.loc[("Employment rate", 2020, sex, age), "value"]}),
                    "2020 employment rate", tolerance=0.006)
    status = table(sheet, "2010 census long form, table 4-2").set_index("Age group")
    status = status.rename(index=lambda a: "16+" if a == "Total" else a.replace("–", "-")).map(num)
    for indicator, rate in [("Employment rate", status["Employed"] / status["Population 16+"]),
                            ("Labour force participation rate", status["Economically active"] / status["Population 16+"])]:
        fail_if(pd.Series({a: r * 100 - rates.loc[(indicator, 2010, "Total", a), "value"] for a, r in rate.items()}),
                f"2010 {indicator.lower()}", tolerance=0.006)


def youth(sheet: dict) -> pd.DataFrame:
    t = table(sheet, "Urban unemployment rate of 16-24")
    months = pd.period_range(t.Month.iloc[0], t.Month.iloc[-1], freq="M").strftime("%Y-%m").tolist()
    if t.Month.tolist() != months:
        raise RuntimeError("youth unemployment: months are not consecutive")
    df = pd.DataFrame({"period": t.Month, "value": t["Unemployment rate"].map(num),
                       "source": t.iloc[:, 4].map(lambda s: SOURCE_YOUTH.format(re.sub(r"^NBS (via )?", "", s)))})
    if not df.value.between(5, 30).all():
        raise RuntimeError("youth unemployment: a value is outside 5-30%")
    return df.assign(indicator=YOUTH, unit="%", sector="合计", sector_en="All industries", level=0,
                     sex="Total", age="16-24")


def zhaopin(sheet: dict) -> pd.DataFrame:
    t = table(sheet, "Zhaopin and CASS")
    indicator = "CVs submitted per job opening, Jan-Oct 2025 (Zhaopin platform)"
    rows = []
    for _, r in t.iterrows():
        common = dict(sector=r["Chinese name"], sector_en=r["Item"], value=num(r["CVs per opening"]))
        if r.Type == "national":  # the total of both breakdowns
            rows += [dict(common, indicator=indicator, level=0, sector_en="All occupations"),
                     dict(common, indicator=indicator.replace("opening,", "opening by city tier,"), level=0,
                          sector_en="All cities")]
        else:
            rows.append(dict(common, level=1, indicator=indicator if r.Type == "occupation"
                             else indicator.replace("opening,", "opening by city tier,")))
    return pd.DataFrame(rows).assign(period=2025, unit="CVs per opening", source=SOURCE_ZHAOPIN)


def shortage(sheet: dict) -> pd.DataFrame:
    rows = []
    categories = table(sheet, "Official shortage lists")
    for name, group in categories.groupby("List", sort=False):
        indicator, period, source = LISTS[name]
        counts = group["Occupations of the 100"].map(int)
        if counts.sum() != 100:
            raise RuntimeError(f"shortage lists: {name} categories sum to {counts.sum()}, not 100")
        for (_, r), value in zip(group.iterrows(), counts):
            remainder = r.Source.startswith("100 minus")
            rows.append(dict(indicator=indicator, period=period, sector=CATEGORIES[r.Category], sector_en=r.Category,
                             level=1, value=value, unit="occupations (of 100)",
                             source=f"Remainder: 100 minus the other categories. {source}" if remainder else source))
    top = table(sheet, "Top 10 of the two shortage lists")
    for name, group in top.groupby("List", sort=False):
        indicator, period, source = LISTS[name]
        if sorted(group.Rank.map(int)) != list(range(1, 11)):
            raise RuntimeError(f"shortage lists: {name} top 10 ranks are not 1-10")
        rows += [dict(indicator=indicator, period=period, sector=r["Chinese name"], sector_en=r.Occupation, level=1,
                      value=int(r.Rank), unit="rank (1 = most short)", source=source) for _, r in group.iterrows()]
    return pd.DataFrame(rows)


def main() -> None:
    sheet = blocks()
    check(sheet)
    print("sheet matches the repo's NBS yearbook, communiqué and census figures")
    for df, name in [(youth(sheet), "china_youth_unemployment"), (zhaopin(sheet), "china_zhaopin_competition"),
                     (shortage(sheet), "china_shortage_rankings")]:
        df["country"] = CHINA
        if df.duplicated(["indicator", "sector", "period"]).any():
            raise RuntimeError(f"{name}: duplicate rows")
        save_tidy(df, f"{MISMATCH}/{name}")


if __name__ == "__main__":
    main()
