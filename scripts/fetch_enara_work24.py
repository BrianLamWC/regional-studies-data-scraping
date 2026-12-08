"""Korea job-centre statistics (고용센터 구인/구직 및 취업현황, Work24), via e-나라지표 indicator 1505.

The Ministry of Employment and Labor publishes these from its Work-Net and EIS systems; e-나라지표 (index.go.kr)
serves the annual table as HTML, no key needed. Annual totals, 2001 on:
  - 구인 new job openings (신규구인인원), 구직 new job applications (신규구직건수)
  - 구인배수 openings per application = 신규구인인원 / 신규구직건수
  - 취업자수 placements (excluding public works jobs), 취업률 placement rate = placements / applications x 100
These are flows over the year. Japan's headline ratio (有効求人倍率) divides active stocks, so compare trends between
the two countries, not levels. Job-centre listings only: private job sites are not counted.
"""
import html
import re

import pandas as pd

from common import KOREA, MISMATCH, RAW, get, save_tidy

URL = "https://www.index.go.kr/unity/potal/eNara/sub/showStblGams3.do"
PARAMS = {"stts_cd": "150501", "idx_cd": "1505", "freq": "Y", "period": "2001:2025"}
SOURCE = "Ministry of Employment and Labor, job-centre statistics (Work-Net/EIS), via e-나라지표 1505"
ROWS = {  # row label -> (indicator, unit)
    "구인": ("New job openings", "openings per year"),
    "구직": ("New job applications", "applications per year"),
    "구인배수": ("New openings-to-applications ratio", "openings per application"),
    "취업자수": ("Job placements", "placements per year"),
    "취업률": ("Placement rate", "% of new applications"),
}


def fetch() -> str:
    """Return the table page, reusing data/raw/enara/1505_annual.html if saved. Delete it to refresh."""
    path = RAW / "enara" / "1505_annual.html"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(get(URL, params=PARAMS).text, encoding="utf-8")
    return path.read_text(encoding="utf-8")


def cells(row: str) -> list[str]:
    return [html.unescape(re.sub(r"<[^>]+>|\s+", " ", c)).strip()
            for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)]


def parse(page: str) -> pd.DataFrame:
    if "구인배수 : 신규구인인원/신규구직건수" not in re.sub(r"\s+", " ", page):
        raise RuntimeError("e-나라지표 1505: the definition note changed, check the indicators")
    tables = re.findall(r"<table.*?</table>", page, re.S)
    if len(tables) != 1:
        raise RuntimeError(f"e-나라지표 1505: expected one table, found {len(tables)}")
    rows = [cells(r) for r in re.findall(r"<tr.*?</tr>", tables[0], re.S)]
    years = [int(y) for y in rows[0][1:]]
    out = []
    for row in rows[1:]:
        if row and row[0] in ROWS:
            indicator, unit = ROWS[row[0]]
            for year, text in zip(years, row[1:]):
                if text:
                    out.append({"indicator": indicator, "unit": unit, "period": year,
                                "value": float(text.replace(",", ""))})
    df = pd.DataFrame(out)
    if set(df.indicator) != {i for i, _ in ROWS.values()}:
        raise RuntimeError(f"e-나라지표 1505: rows missing, found {sorted(df.indicator.unique())}")
    return df


def check(df: pd.DataFrame) -> None:
    wide = df.pivot(index="period", columns="indicator", values="value")
    ratio = wide["New job openings"] / wide["New job applications"]
    if (ratio - wide["New openings-to-applications ratio"]).abs().max() > 0.006:
        raise RuntimeError("openings / applications doesn't match the published ratio")
    rate = wide["Job placements"] / wide["New job applications"] * 100
    if (rate - wide["Placement rate"]).abs().max() > 0.06:
        raise RuntimeError("placements / applications doesn't match the published placement rate")


def main() -> None:
    df = parse(fetch())
    check(df)
    df["country"], df["source"] = KOREA, SOURCE
    df["sector"], df["sector_en"], df["level"] = "전체", "All occupations", 0
    save_tidy(df.sort_values(["indicator", "period"]), f"{MISMATCH}/enara_korea_work24")


if __name__ == "__main__":
    main()
