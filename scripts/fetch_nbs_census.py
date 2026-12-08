"""China population census 2010 and 2020, long form: employed persons by age, sex and industry, and rates by age and sex.

NBS publishes the census yearbooks on stats.gov.cn: 2020 tables as .xls, 2010 tables as HTML. Table 4-5
全国分年龄、性别、行业大类的就业人口 gives employed persons aged 16+ by 5-year age group, sex, industry section
(门类) and division (大类). Long-form figures are counts from the 10% long-form sample, not population totals,
so use them for shares (e.g. the age mix of each sector), not levels.
The 2010 census used industry classification GB/T 4754-2002 and 2020 used GB/T 4754-2017: the 20 sections match
but were renamed and reordered, so 2010 sections take their 2017 names (SECTIONS_2002 below). Divisions keep each
year's own names.
Rates by age and sex divide long-form counts by long-form counts:
  - 2020: employed (table 4-5 totals) / population (table 1-4 全国分年龄、性别的人口, single years summed to the
    same age groups). The 2020 long form has no unemployment question, so there is only an employment rate.
  - 2010: table 4-2 全国分年龄、性别的16岁及以上人口的就业状况 gives population 16+, economically active, employed
    and unemployed, so participation, employment and unemployment rates.
"""
import html
import re
import unicodedata

import pandas as pd

from common import CHINA, MISMATCH, NEW_JOBS, RAW, download, save_tidy

BASE = "https://www.stats.gov.cn/sj/pcsj/rkpc/"
FILES = {2020: "7rp/zk/html/B0405.xls", 2010: "6rp/html/B0405a.htm"}
POPULATION_FILES = {2020: "7rp/zk/html/B0104.xls", 2010: "6rp/html/B0402a.htm"}
SOURCE = "NBS, {year} Population Census long-form table 4-5 (10% sample)"
SOURCE_RATES = {2020: "NBS, 2020 Population Census long form: table 4-5 employed / table 1-4 population (10% sample)",
                2010: "NBS, 2010 Population Census long-form table 4-2 (10% sample)"}
UNIT = "persons (10% long-form sample count)"
UNIT_RATE = "% (computed from long-form sample counts)"
AGES = ["16-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49", "50-54", "55-59", "60-64", "65-69", "70-74", "75+"]
# GB/T 4754-2017 sections in order, with English names
SECTIONS = {
    "农、林、牧、渔业": "Agriculture, forestry, animal husbandry & fishery",
    "采矿业": "Mining",
    "制造业": "Manufacturing",
    "电力、热力、燃气及水生产和供应业": "Electricity, heat, gas & water supply",
    "建筑业": "Construction",
    "批发和零售业": "Wholesale & retail trade",
    "交通运输、仓储和邮政业": "Transport, storage & postal services",
    "住宿和餐饮业": "Accommodation & catering",
    "信息传输、软件和信息技术服务业": "Information transmission, software & IT services",
    "金融业": "Finance",
    "房地产业": "Real estate",
    "租赁和商务服务业": "Leasing & business services",
    "科学研究和技术服务业": "Scientific research & technical services",
    "水利、环境和公共设施管理业": "Water, environment & public facilities management",
    "居民服务、修理和其他服务业": "Resident, repair & other services",
    "教育": "Education",
    "卫生和社会工作": "Health & social work",
    "文化、体育和娱乐业": "Culture, sports & entertainment",
    "公共管理、社会保障和社会组织": "Public administration, social security & social organisations",
    "国际组织": "International organisations",
}
# GB/T 4754-2002 section names (2010 census) that differ from 2017
SECTIONS_2002 = {
    "电力、燃气及水的生产和供应业": "电力、热力、燃气及水生产和供应业",
    "信息传输、计算机服务和软件业": "信息传输、软件和信息技术服务业",
    "科学研究、技术服务和地质勘查业": "科学研究和技术服务业",
    "居民服务和其他服务业": "居民服务、修理和其他服务业",
    "卫生、社会保障和社会福利业": "卫生和社会工作",
    "公共管理和社会组织": "公共管理、社会保障和社会组织",
}
SEX = {"总计": "Total", "男": "Male", "女": "Female"}


def clean(text) -> str:
    text = unicodedata.normalize("NFKC", "" if pd.isna(text) else str(text))
    return re.sub(r"\s", "", text)


def age_label(text: str) -> str:
    """'16-19岁' -> '16-19', '75岁及以上' -> '75+'."""
    text = text.replace("岁", "")
    return text.replace("及以上", "+")


def grid_2020(path) -> tuple[list[str], list[str], pd.DataFrame]:
    """Return (section per column, division-or-小计 per column, body rows) from the .xls."""
    df = pd.read_excel(path, header=None)
    top = df.iloc[3].map(clean).replace("", pd.NA).ffill().fillna("").tolist()
    sub = df.iloc[4].map(clean).tolist()
    return top, sub, df.iloc[5:]


def html_rows(path) -> list[list[str]]:
    text = path.read_bytes().decode("gb18030")
    return [[clean(html.unescape(re.sub(r"<[^>]+>", "", c))) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S | re.I)]
            for tr in re.findall(r"<tr.*?</tr>", text, re.S | re.I)]


def grid_2010(path) -> tuple[list[str], list[str], pd.DataFrame]:
    """The 2010 HTML splits each header over five rows ('一、农、' / '林、牧、' / '渔业'): join them."""
    rows = html_rows(path)
    width = max(len(r) for r in rows)
    header = ["".join(r[c] for r in rows[3:8] if len(r) == width) for c in range(width)]
    top, sub, section = [], [], ""
    for h in header:
        if m := re.match(r"^[一二三四五六七八九十]+、(.+)$", h):  # section column: its own subtotal
            section = m.group(1)
            top.append(section), sub.append("小计")
        else:
            top.append(section), sub.append(re.sub(r"^\d+\.", "", h))
    body = pd.DataFrame([r for r in rows[8:] if len(r) == width])
    return top, sub, body


def parse(year: int, path) -> pd.DataFrame:
    top, sub, body = grid_2020(path) if year == 2020 else grid_2010(path)
    columns = {}  # column -> (sector, sector_en, level)
    for c in range(2, len(top)):
        section = SECTIONS_2002.get(top[c], top[c]) if year == 2010 else top[c]
        if section not in SECTIONS:
            raise RuntimeError(f"{year}: unknown section {top[c]!r} in column {c}")
        if sub[c] == "小计":
            columns[c] = (section, SECTIONS[section], 1)
        elif sub[c]:
            columns[c] = (f"{section}/{sub[c]}", f"{SECTIONS[section]}/", 2)
    columns[1] = ("合计", "All industries", 0)
    found = {s for s, _, level in columns.values() if level == 1}
    if found != set(SECTIONS):
        raise RuntimeError(f"{year}: sections missing {set(SECTIONS) - found}")

    rows, sex = [], None
    for _, r in body.iterrows():
        label = clean(r.iloc[0])
        if label in SEX:
            sex, age = SEX[label], "16+"
        elif re.match(r"^\d+(-\d+岁|岁及以上)$", label):
            age = age_label(label)
        else:
            continue
        for c, (sector, sector_en, level) in columns.items():
            value = pd.to_numeric(str(r.iloc[c]).replace(",", ""), errors="coerce")
            if pd.notna(value):
                rows.append({"sector": sector, "sector_en": sector_en.rstrip("/"), "level": level,
                             "sex": sex, "age": age, "period": year, "value": float(value)})
    df = pd.DataFrame(rows)
    df["source"] = SOURCE.format(year=year)
    check(year, df)
    return df


def check(year: int, df: pd.DataFrame) -> None:
    def gap(a, b):
        return (a / b - 1).abs().max()
    total = df[df.level == 0].set_index(["sex", "age"])["value"]
    sections = df[df.level == 1].groupby(["sex", "age"])["value"].sum()
    by_sex = total.xs("16+", level="age")
    ages = total.drop("16+", level="age").groupby("sex").sum()
    for name, g in [("sections vs total", gap(sections, total)),
                    ("men + women vs total", abs((by_sex["Male"] + by_sex["Female"]) / by_sex["Total"] - 1)),
                    ("age groups vs total", gap(ages, by_sex))]:
        if g > 0.001:
            raise RuntimeError(f"{year}: {name} differ by {g:.2%}")


def bounds(age: str) -> tuple[int, int]:
    lo, _, hi = age.rstrip("+").partition("-")
    return int(lo), int(hi) if hi else 200


def population_2020(path) -> pd.Series:
    """Table 1-4 -> population by (sex, age) for AGES and 16+, summed from the single-year rows."""
    df = pd.read_excel(path, header=None)
    header = [clean(c) for c in df.iloc[4, 1:4]]
    if header != ["合计", "男", "女"]:
        raise RuntimeError(f"2020 table 1-4: unexpected columns {header}")
    single, total = {}, None
    for _, r in df.iterrows():
        label = clean(r.iloc[0])
        if m := re.fullmatch(r"(\d+)(?:\.0)?|(\d+)岁及以上", label):
            single[int(m[1] or m[2])] = dict(zip(["Total", "Male", "Female"], r.iloc[1:4].astype(float)))
        elif label == "总计":
            total = dict(zip(["Total", "Male", "Female"], r.iloc[1:4].astype(float)))
    if sorted(single) != list(range(101)):
        raise RuntimeError("2020 table 1-4: single years 0-99 and 100+ not all found")
    out = {}
    for sex in ["Total", "Male", "Female"]:
        if abs(sum(v[sex] for v in single.values()) - total[sex]) > 0.5:
            raise RuntimeError(f"2020 table 1-4: single years don't add up to the total ({sex})")
        for age in AGES + ["16+"]:
            lo, hi = bounds(age)
            out[(sex, age)] = sum(v[sex] for a, v in single.items() if lo <= a <= hi)
    return pd.Series(out).rename_axis(["sex", "age"])


def activity_2010(path) -> pd.DataFrame:
    """Table 4-2 -> population 16+, active, employed, unemployed and inactive by (sex, age)."""
    rows = html_rows(path)
    if rows[3][1:] != ["16岁及", "经济活动人口", "非经济"] or rows[5] != ["人口", "小计", "正在工作", "暂未工作", "人口"]:
        raise RuntimeError("2010 table 4-2: unexpected header")
    out, sex = {}, None
    for r in rows[6:]:
        if len(r) != 8 or not r[1]:
            continue
        if r[0] in SEX:
            sex, age = SEX[r[0]], "16+"
        elif re.match(r"^\d+(-\d+岁|岁及以上)$", r[0]):
            age = age_label(r[0])
        else:  # single years
            continue
        # columns: population 16+, active, employed (subtotal, at work, temporarily away), unemployed, inactive
        pop, active, employed, _, _, unemployed, inactive = map(float, r[1:])
        out[(sex, age)] = dict(population=pop, active=active, employed=employed, unemployed=unemployed,
                               inactive=inactive)
    df = pd.DataFrame(out).T.rename_axis(["sex", "age"])
    if (df.active != df.employed + df.unemployed).any() or (df.population != df.active + df.inactive).any():
        raise RuntimeError("2010 table 4-2: active != employed + unemployed, or population != active + inactive")
    if set(df.index) != {(s, a) for s in ("Total", "Male", "Female") for a in AGES + ["16+"]}:
        raise RuntimeError("2010 table 4-2: age groups or sexes missing")
    return df


def rates(employment: pd.DataFrame) -> pd.DataFrame:
    """Rates by sex x age for 2010 and 2020; employment is the table 4-5 output (its all-industries rows)."""
    employed = employment[employment.level == 0].set_index(["period", "sex", "age"])["value"]
    path = download(BASE + POPULATION_FILES[2020], RAW / "nbs" / "census2020_B0104.xls")
    figures = {2020: {"Employment rate": employed[2020] / population_2020(path) * 100}}
    path = download(BASE + POPULATION_FILES[2010], RAW / "nbs" / "census2010_B0402a.htm")
    a = activity_2010(path)
    if (a.employed != employed[2010].reindex(a.index)).any():
        raise RuntimeError("2010: table 4-2 employed differs from table 4-5")
    figures[2010] = {"Labour force participation rate": a.active / a.population * 100,
                     "Employment rate": a.employed / a.population * 100,
                     "Unemployment rate": a.unemployed / a.active * 100}
    rows = [dict(period=year, indicator=indicator, sex=sex, age=age, value=round(value, 2), source=SOURCE_RATES[year])
            for year, items in figures.items() for indicator, series in items.items()
            for (sex, age), value in series.items()]
    df = pd.DataFrame(rows).assign(country=CHINA, sector="合计", sector_en="All industries", level=0, unit=UNIT_RATE)
    if df.value.isna().any() or not df.value.between(0, 100).all():
        raise RuntimeError("rates: missing or out-of-range values")
    return df.sort_values(["indicator", "period", "sex", "age"])


def main() -> None:
    frames = []
    for year, file in FILES.items():
        path = download(BASE + file, RAW / "nbs" / f"census{year}_{file.rsplit('/', 1)[-1]}")
        frames.append(parse(year, path))
        print(f"{year}: {len(frames[-1]):,} rows, total {frames[-1].query('level == 0 and sex == \"Total\" and age == \"16+\"').value.iat[0]:,.0f}")
    df = pd.concat(frames, ignore_index=True)
    df["country"], df["indicator"], df["unit"] = CHINA, "Employed persons", UNIT
    if df.duplicated(["sector", "sex", "age", "period"]).any():
        raise RuntimeError("duplicate rows")
    save_tidy(df.sort_values(["period", "level", "sector", "sex", "age"]), f"{NEW_JOBS}/nbs_china_census_employment")
    r = rates(df)
    save_tidy(r[r.indicator != "Unemployment rate"], f"{NEW_JOBS}/nbs_china_census_employment_rates")
    save_tidy(r[r.indicator == "Unemployment rate"], f"{MISMATCH}/nbs_china_census_unemployment_rate")


if __name__ == "__main__":
    main()
