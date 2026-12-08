"""China occupation shortage lists (supplementary, not survey statistics).

  - Beijing 2025: 技能人才需求目录 (skilled-worker demand catalogue), part two of the 北京市新质生产力人力资源开发目录
    （2025年版） published by the Beijing Municipal Human Resources and Social Security Bureau in September 2025.
    For 73 occupations it gives the national occupation code, a median annual salary and an urgency rating
    (非常 / 比较 / 一般急需紧缺). The bureau publishes it as a text PDF, which the script parses with pypdf.
    The bureau's server refuses scripted downloads (HTTP 403), so if data/raw/beijing/ has no copy, open
    BEIJING_2025 in a browser and save the PDF there under the name the error message gives.
The other lists named in the group's source sheet can't be fetched by script: see data-sources.md (China, unofficial).
Ratings are coded 3 = 非常急需紧缺 (very urgent), 2 = 比较急需紧缺 (fairly urgent), 1 = 一般急需紧缺 (urgent).
"""
import re

import pandas as pd
import pypdf

import requests

from common import CHINA, MISMATCH, RAW, download, save_tidy

BEIJING_2025 = "https://rsj.beijing.gov.cn/xxgk/2024qt/202509/W020250912341854990184.pdf"
SOURCE = "Beijing Municipal HRSS Bureau, 北京市新质生产力人力资源开发目录（2025年版）, 技能人才需求目录"
RATING = {"非常": 3, "比较": 2, "一般": 1}
EXPECTED_ROWS = 73
ROW = re.compile(r"^\s*(?P<n>\d{1,3})\s+(?P<name>.*?)\s+(?P<code>\d-\d{2}-\d{2}-\d{2}(?:-\d{2})?|[—─-])\s*"
                 r"(?P<desc>.*?)\s+(?P<salary>\d{1,3}(?:\.\d)?)\s+(?P<rating>非常|比较|一般)急需紧缺")
MARKER = re.compile(r"\s+(L/S|L|S)$")  # occupation-classification flags: L green, S digital


def parse_beijing(path) -> list[dict]:
    lines = [l for page in pypdf.PdfReader(path).pages for l in page.extract_text(extraction_mode="layout").splitlines()]
    rows = []
    for i, line in enumerate(lines):
        m = ROW.match(line)
        if not m:
            continue
        # The industry label (产业) can share the line, left of the name and a wide gap away: keep the last chunk.
        chunks = [c for c in re.split(r"\s{2,}", m["name"].strip()) if not re.fullmatch(r"L/S|L|S", c)]
        name = chunks[-1] if chunks else ""
        # A long name wraps onto the next line, in the same columns as the name.
        start, end = m.start("name") + m["name"].find(name), m.start("code")
        following = lines[i + 1][start:end].strip() if i + 1 < len(lines) else ""
        if following and not re.match(r"^\d", following) and not ROW.match(lines[i + 1]):
            name += following
        name = MARKER.sub("", re.sub(r"\s+", " ", name)).replace(" ", "")
        code = m["code"] if m["code"][0].isdigit() else ""
        sector = f"{name} ({code})" if code else name
        common = dict(sector=sector, sector_en=code, level=1, period=2025, source=SOURCE)
        rows.append(dict(common, indicator="Shortage rating (Beijing 2025 skilled-worker catalogue)",
                         unit="3 = very urgent, 2 = fairly urgent, 1 = urgent", value=RATING[m["rating"]]))
        rows.append(dict(common, indicator="Median annual salary (Beijing 2025 skilled-worker catalogue)",
                         unit="10,000 yuan", value=float(m["salary"])))
    numbers = sorted({int(ROW.match(l)["n"]) for l in lines if ROW.match(l)})
    if numbers != list(range(1, EXPECTED_ROWS + 1)):
        raise RuntimeError(f"Beijing 2025 list: expected rows 1-{EXPECTED_ROWS}, missing "
                           f"{sorted(set(range(1, EXPECTED_ROWS + 1)) - set(numbers))}")
    return rows


def main() -> None:
    path = RAW / "beijing" / "skilled_worker_demand_catalogue_2025.pdf"
    try:
        download(BEIJING_2025, path)
    except requests.HTTPError as error:
        raise SystemExit(f"{error}\nDownload {BEIJING_2025} in a browser and save it as {path}") from None
    df = pd.DataFrame(parse_beijing(path))
    df["country"] = CHINA
    if df.duplicated(["indicator", "sector"]).any():
        raise RuntimeError(f"duplicate occupations: {df[df.duplicated(['indicator', 'sector'])].sector.tolist()}")
    save_tidy(df.sort_values(["indicator", "sector"]), f"{MISMATCH}/china_shortage_lists")


if __name__ == "__main__":
    main()
