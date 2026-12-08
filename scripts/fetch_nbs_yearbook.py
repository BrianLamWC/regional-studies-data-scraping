"""China employment and unemployment: China Statistical Yearbook 2025 (data to 2024) plus the 2025 Statistical Communiqué.

The yearbook tables on stats.gov.cn are published only as images (html/E04-NN.jpg; no .xls), and the NBS data
portal blocks scripted access. So the three tables below were transcribed by hand from the images, which the script
downloads to data/raw/nbs/yearbook2025/ for proofreading. Each table is checked against its own totals:
  - 4-1 Employment, 2020-2024: labour force, employed, urban/rural, registered and surveyed unemployment
  - 4-2 Employed persons at year-end by three strata of industry, 2000-2024 (earlier years are in the image)
  - 4-6 Employed persons in urban non-private units at year-end by sector, 2005, 2010, 2015-2024
The communiqué (国民经济和社会发展统计公报, 28 Feb 2026) is HTML, so its 2025 figures are read from the page text.
2025 by stratum, until the 2026 yearbook prints it: tertiary comes from NBS's 2025 Social and Livelihood Statistical
Report (HTML, read like the communiqué); secondary is MOHRSS's 2025 figure via CEIC, which the group's China data
sheet gives and no script can check (mohrss.gov.cn blocks scripts, CEIC is paid); primary is the remainder.
Employment is year-end, in 10,000 persons (万人). Years 1991-2019 were revised to the 2020 census.
Urban non-private units (城镇非私营单位) exclude private firms and the self-employed: about a fifth of employment.
"""
import io
import re
import html

import pandas as pd

from common import CHINA, MISMATCH, NEW_JOBS, RAW, download, get, save_tidy

YEARBOOK = "https://www.stats.gov.cn/sj/ndsj/2025/html/{table}.jpg"
COMMUNIQUE = "https://www.stats.gov.cn/sj/zxfb/202602/t20260228_1962662.html"
SOURCE_YB = "NBS, China Statistical Yearbook 2025, table {table} (transcribed from the published image)"
SOURCE_COMM = "NBS, Statistical Communiqué on the 2025 National Economic and Social Development (28 Feb 2026)"
LIVELIHOOD = "https://www.stats.gov.cn/sj/zxfb/202610/t20261030_1965711.html"
SOURCE_LIVE = "NBS, 2025 Social and Livelihood Statistical Report (社会民生统计报告, 30 Oct 2026)"
SECONDARY_2025 = 20576  # 205.76 million
SOURCE_SECONDARY = ("MOHRSS 2025 figure via CEIC, as given in the group's China data sheet "
                    "(not checked against the bulletin, which scripts can't reach)")
SOURCE_PRIMARY = "Remainder: 2025 total (NBS communiqué) - secondary (MOHRSS via CEIC) - tertiary (NBS livelihood report)"
TENK = "10,000 persons"

# Table 4-1 Employment (E04-01.jpg), columns 2020 2021 2022 2023 2024
TABLE_4_1 = """
item                          2020   2021   2022   2023   2024
labour_force                  78392  78024  76863  77216  76657
employed                      75064  74652  73351  74041  73439
urban_employed                46271  46773  45931  47032  47345
rural_employed                28793  27879  27420  27009  26094
urban_non_private             17039  17015  16701  16368  16511
registered_unemployed_urban   1160   1040   1203   1074   1102
surveyed_rate_average         5.6    5.1    5.6    5.2    5.1
surveyed_rate_year_end        5.2    5.1    5.5    5.1    5.1
"""
# Table 4-2 Employed persons by three strata of industry (E04-02.jpg): total, primary, secondary, tertiary
# (10,000 persons), then the published composition in % used to check the transcription.
TABLE_4_2 = """
year  total  primary  secondary  tertiary  pct_primary  pct_secondary  pct_tertiary
2000  72085  36043    16219      19823     50.0         22.5           27.5
2001  72797  36399    16234      20165     50.0         22.3           27.7
2002  73280  36640    15682      20958     50.0         21.4           28.6
2003  73736  36204    15927      21605     49.1         21.6           29.3
2004  74264  34830    16709      22725     46.9         22.5           30.6
2005  74647  33442    17766      23439     44.8         23.8           31.4
2006  74978  31941    18894      24143     42.6         25.2           32.2
2007  75321  30731    20186      24404     40.8         26.8           32.4
2008  75564  29923    20553      25087     39.6         27.2           33.2
2009  75828  28890    21080      25857     38.1         27.8           34.1
2010  76105  27931    21842      26332     36.7         28.7           34.6
2011  76196  26472    22539      27185     34.7         29.6           35.7
2012  76254  25535    23226      27493     33.5         30.4           36.1
2013  76301  23838    23142      29321     31.3         30.3           38.4
2014  76349  22372    23057      30920     29.3         30.2           40.5
2015  76320  21418    22644      32258     28.0         29.7           42.3
2016  76245  20908    22295      33042     27.4         29.3           43.3
2017  76058  20295    21762      34001     26.7         28.6           44.7
2018  75782  19515    21356      34911     25.7         28.2           46.1
2019  75447  18652    21234      35561     24.7         28.2           47.1
2020  75064  17715    21543      35806     23.6         28.7           47.7
2021  74652  17072    21712      35868     22.9         29.1           48.0
2022  73351  17663    21105      34583     24.1         28.8           47.1
2023  74041  16882    21520      35639     22.8         29.1           48.1
2024  73439  16298    21275      35866     22.2         29.0           48.8
"""
# Table 4-6 Employed persons in urban non-private units by sector (E04-06.jpg), 10,000 persons.
# Column order as printed: total, then the 19 GB/T 4754-2017 sections A-S.
TABLE_4_6 = """
year  total    A      B      C       D      E       F      G      H      I      J      K      L      M      N      O     P       Q       R      S
2005  11404.0  446.3  509.2  3210.9  299.9  926.6   544.0  613.9  181.2  130.1  359.3  146.5  218.5  227.7  180.4  53.9  1483.2  508.9   122.5  1240.8
2010  13051.5  375.7  562.0  3637.2  310.5  1267.5  535.1  631.1  209.2  185.8  470.1  211.6  310.1  292.3  218.9  60.2  1581.8  632.5   131.4  1428.5
2015  18062.5  270.0  545.8  5068.7  396.0  2796.0  883.3  854.4  276.1  349.9  606.8  417.3  474.0  410.6  273.3  75.2  1736.5  841.6   149.1  1637.8
2016  17888.1  263.2  490.9  4893.8  387.6  2724.7  875.0  849.5  269.7  364.1  665.2  431.7  488.4  419.6  269.6  75.4  1729.2  867.0   150.8  1672.6
2017  17643.8  255.4  455.4  4635.5  377.0  2643.2  842.8  843.9  265.9  395.4  688.8  444.8  522.6  420.4  268.5  78.2  1730.4  897.9   152.2  1725.6
2018  17258.2  192.6  414.4  4178.3  369.2  2710.9  823.3  819.0  269.8  424.3  699.3  466.0  529.5  411.5  260.6  77.4  1735.6  912.4   146.6  1817.5
2019  17161.8  134.1  367.7  3832.0  373.1  2270.5  830.0  815.5  265.2  455.3  826.1  510.3  660.4  434.3  244.5  86.3  1909.3  1006.2  151.2  1989.8
2020  17039.1  85.7   352.1  3805.5  379.7  2153.3  786.9  812.2  256.6  487.1  859.0  525.4  643.6  431.2  245.6  82.8  1958.9  1051.9  149.5  1972.2
2021  17014.5  86.8   344.8  3828.0  382.0  1971.9  797.5  798.1  265.3  519.2  818.5  529.3  680.3  450.1  252.6  85.9  1971.9  1094.7  151.7  1985.8
2022  16700.7  78.9   340.9  3738.4  375.3  1835.2  785.3  776.2  255.0  529.2  739.6  511.5  738.3  455.8  253.6  90.1  1950.6  1114.5  146.5  1985.8
2023  16368.3  69.3   329.3  3577.8  361.0  1638.1  782.4  767.9  288.4  529.5  692.4  509.4  827.8  451.7  257.9  85.2  1940.5  1126.9  147.0  1985.8
2024  16511.2  66.2   326.3  3681.8  357.6  1353.1  776.2  767.3  290.0  553.4  792.8  522.1  910.8  482.1  274.4  89.8  1949.0  1132.3  159.1  2026.8
"""
SECTIONS = {  # GB/T 4754-2017 section: (Chinese name, English name as in the yearbook)
    "A": ("农、林、牧、渔业", "Agriculture, forestry, animal husbandry & fishery"),
    "B": ("采矿业", "Mining"),
    "C": ("制造业", "Manufacturing"),
    "D": ("电力、热力、燃气及水生产和供应业", "Electricity, heat, gas & water supply"),
    "E": ("建筑业", "Construction"),
    "F": ("批发和零售业", "Wholesale & retail trade"),
    "G": ("交通运输、仓储和邮政业", "Transport, storage & postal services"),
    "H": ("住宿和餐饮业", "Accommodation & catering"),
    "I": ("信息传输、软件和信息技术服务业", "Information transmission, software & IT services"),
    "J": ("金融业", "Finance"),
    "K": ("房地产业", "Real estate"),
    "L": ("租赁和商务服务业", "Leasing & business services"),
    "M": ("科学研究和技术服务业", "Scientific research & technical services"),
    "N": ("水利、环境和公共设施管理业", "Water, environment & public facilities management"),
    "O": ("居民服务、修理和其他服务业", "Resident, repair & other services"),
    "P": ("教育", "Education"),
    "Q": ("卫生和社会工作", "Health & social work"),
    "R": ("文化、体育和娱乐业", "Culture, sports & entertainment"),
    "S": ("公共管理、社会保障和社会组织", "Public administration, social security & social organisations"),
}
STRATA = {"primary": ("第一产业", "Primary industry"), "secondary": ("第二产业", "Secondary industry"),
          "tertiary": ("第三产业", "Tertiary industry")}
TOTAL = ("合计", "Total")
# communiqué sentence pattern -> (indicator, unit, file)
COMMUNIQUE_FIGURES = {
    r"年末全国就业人员(\d+)万人": ("Employed persons, year-end", TENK, NEW_JOBS),
    r"其中城镇就业人员(\d+)万人": ("Urban employed persons, year-end", TENK, NEW_JOBS),
    r"全年全国城镇新增就业(?:\[\d+\])?(\d+)万人": ("New urban jobs", TENK, NEW_JOBS),
    r"全国农民工(?:\[\d+\])?总量(\d+)万人": ("Migrant workers", TENK, NEW_JOBS),
    r"全年全国城镇调查失业率平均值为([\d.]+)%": ("Surveyed urban unemployment rate, annual average", "%", MISMATCH),
    r"年末全国城镇调查失业率为([\d.]+)%": ("Surveyed urban unemployment rate, year-end", "%", MISMATCH),
}
ITEMS_4_1 = {  # row -> (indicator, unit, file); employed persons come from table 4-2
    "labour_force": ("Labour force, year-end", TENK, NEW_JOBS),
    "urban_employed": ("Urban employed persons, year-end", TENK, NEW_JOBS),
    "rural_employed": ("Rural employed persons, year-end", TENK, NEW_JOBS),
    "registered_unemployed_urban": ("Registered unemployed persons, urban", TENK, MISMATCH),
    "surveyed_rate_average": ("Surveyed urban unemployment rate, annual average", "%", MISMATCH),
    "surveyed_rate_year_end": ("Surveyed urban unemployment rate, year-end", "%", MISMATCH),
}


def table(text: str) -> pd.DataFrame:
    return pd.read_csv(io.StringIO(text.strip()), sep=r"\s+", index_col=0)


def check_yearbook(t1: pd.DataFrame, t2: pd.DataFrame, t6: pd.DataFrame) -> None:
    def fail(msg):
        raise RuntimeError(f"transcription check failed: {msg}; compare with data/raw/nbs/yearbook2025/")
    strata = t2[list(STRATA)].sum(axis=1)
    if (strata - t2["total"]).abs().max() > 2:
        fail(f"4-2 strata don't add up to the total, worst year {(strata - t2['total']).abs().idxmax()}")
    for s in STRATA:
        share = t2[s] / t2["total"] * 100
        if (share - t2[f"pct_{s}"]).abs().max() > 0.1:  # NBS computes the shares from unrounded counts
            fail(f"4-2 {s} share doesn't match the printed composition, year {(share - t2[f'pct_{s}']).abs().idxmax()}")
    sections = t6[list(SECTIONS)].sum(axis=1)
    if (sections - t6["total"]).abs().max() > 1.5:  # 19 cells rounded to 0.1; International orgs. not printed
        fail(f"4-6 sections don't add up to the total, worst year {(sections - t6['total']).abs().idxmax()}")
    t1 = t1.T
    t1.index = t1.index.astype(int)
    if ((t1.urban_employed + t1.rural_employed) != t1.employed).any():
        fail("4-1 urban + rural employed != employed")
    if (t1.employed != t2.loc[t1.index, "total"]).any():
        fail("4-1 employed != 4-2 total")
    if ((t1.urban_non_private - t6.loc[t1.index, "total"]).abs() > 0.5).any():
        fail("4-1 urban non-private units != 4-6 total")


def yearbook_rows() -> list[dict]:
    for t in ("E04-01", "E04-02", "E04-06"):  # keep the images next to the transcription for proofreading
        download(YEARBOOK.format(table=t), RAW / "nbs" / "yearbook2025" / f"{t}.jpg")
    t1, t2, t6 = table(TABLE_4_1), table(TABLE_4_2), table(TABLE_4_6)
    check_yearbook(t1, t2, t6)
    rows = []
    for item, (indicator, unit, file) in ITEMS_4_1.items():
        for year, value in t1.loc[item].items():
            rows.append(dict(indicator=indicator, unit=unit, file=file, period=int(year), value=float(value),
                             sector=TOTAL[0], sector_en=TOTAL[1], level=0, source=SOURCE_YB.format(table="4-1")))
    for year, r in t2.iterrows():
        for key, (name, name_en, level) in {"total": (*TOTAL, 0), **{s: (*STRATA[s], 1) for s in STRATA}}.items():
            rows.append(dict(indicator="Employed persons, year-end", unit=TENK, file=NEW_JOBS, period=int(year),
                             value=float(r[key]), sector=name, sector_en=name_en, level=level,
                             source=SOURCE_YB.format(table="4-2")))
    for year, r in t6.iterrows():
        for key, (name, name_en, level) in {"total": (*TOTAL, 0), **{s: (*SECTIONS[s], 1) for s in SECTIONS}}.items():
            rows.append(dict(indicator="Employed persons in urban non-private units, year-end", unit=TENK,
                             file=NEW_JOBS, period=int(year), value=float(r[key]), sector=name, sector_en=name_en,
                             level=level, source=SOURCE_YB.format(table="4-6")))
    return rows


def page_text(url: str, name: str) -> str:
    path = RAW / "nbs" / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(get(url).content)
    page = path.read_bytes().decode("utf-8")
    return re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>", "", page, flags=re.S))))


def one(pattern: str, text: str, where: str) -> str:
    found = set(re.findall(pattern, text))  # NBS pages carry the text twice
    if len(found) != 1:
        raise RuntimeError(f"{where}: expected one value for {pattern!r}, found {sorted(found)}")
    return found.pop()


def communique_rows() -> list[dict]:
    text = page_text(COMMUNIQUE, "communique2025.html")
    return [dict(indicator=indicator, unit=unit, file=file, period=2025, value=float(one(pattern, text, "communiqué")),
                 sector=TOTAL[0], sector_en=TOTAL[1], level=0, source=SOURCE_COMM)
            for pattern, (indicator, unit, file) in COMMUNIQUE_FIGURES.items()]


def strata_2025_rows(total: float) -> list[dict]:
    text = page_text(LIVELIHOOD, "livelihood2025.html")
    if float(one(r"我国就业人员(\d+)万人", text, "livelihood report")) != total:
        raise RuntimeError("livelihood report and communiqué disagree on 2025 employment")
    tertiary = float(one(r"第三产业就业人员(\d+)万人", text, "livelihood report"))
    share = float(one(r"第三产业就业人员\d+万人，占全国就业人员的比重为([\d.]+)%", text, "livelihood report"))
    if abs(tertiary / total * 100 - share) > 0.1:
        raise RuntimeError(f"livelihood report: tertiary {tertiary} is not {share}% of {total}")
    values = {"tertiary": (tertiary, SOURCE_LIVE), "secondary": (SECONDARY_2025, SOURCE_SECONDARY),
              "primary": (total - SECONDARY_2025 - tertiary, SOURCE_PRIMARY)}
    return [dict(indicator="Employed persons, year-end", unit=TENK, file=NEW_JOBS, period=2025, value=float(value),
                 sector=STRATA[s][0], sector_en=STRATA[s][1], level=1, source=source)
            for s, (value, source) in values.items()]


def main() -> None:
    communique = communique_rows()
    total_2025 = next(r["value"] for r in communique if r["indicator"] == "Employed persons, year-end")
    df = pd.DataFrame(yearbook_rows() + communique + strata_2025_rows(total_2025))
    df["country"] = CHINA
    if df.duplicated(["indicator", "sector", "period"]).any():
        raise RuntimeError("duplicate rows")
    df = df.sort_values(["indicator", "level", "sector", "period"])
    save_tidy(df[df.file == NEW_JOBS], f"{NEW_JOBS}/nbs_china_employment")
    save_tidy(df[df.file == MISMATCH], f"{MISMATCH}/nbs_china_unemployment")


if __name__ == "__main__":
    main()
