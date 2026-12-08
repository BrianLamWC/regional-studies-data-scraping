"""Shared paths and helpers for the Japan, Korea and China data pipeline."""
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
CHARTS = ROOT / "charts"
# Processed CSVs and charts sit in one folder per Group 2 analysis that uses them; the rest is background.
NEW_JOBS = "4_new_jobs"      # #4 who got the new jobs, #4b who isn't working
MISMATCH = "5_mismatch"      # #5 shortage vs crowded sectors, unemployment vs openings
BACKGROUND = "background"    # population, GDP and national accounts used to choose the sectors and period

# ISO 3166 alpha-3 codes, as used by the ILO, OECD, UN and World Bank.
JAPAN, KOREA, CHINA = "JPN", "KOR", "CHN"
COUNTRIES = [JAPAN, KOREA, CHINA]

# Every processed file uses this long layout so sources can be stacked.
# level: 0 = total, 1 = top-level sector, 2+ = sub-sector. sector holds a "parent/child" path below level 1.
# period: a year, "YYYYQn" for quarterly or "YYYY-MM" for monthly data.
TIDY_COLUMNS = ["country", "source", "indicator", "sector", "sector_en", "level", "period", "value", "unit"]
# Written after TIDY_COLUMNS only by sources that split their figures by them (e.g. the Labour Force Survey).
# sex is Total / Male / Female; age is a band such as "15-19", "70+" or "15-64".
OPTIONAL_COLUMNS = ["sex", "age"]

# ISIC Rev. 4 sections, shared by the OECD and ILO files so their sector labels match.
ISIC4 = {
    "A": "Agriculture, forestry & fishing", "B": "Mining & quarrying", "C": "Manufacturing",
    "D": "Electricity, gas, steam & air conditioning", "E": "Water supply, sewerage & waste",
    "F": "Construction", "G": "Wholesale & retail trade", "H": "Transport & storage",
    "I": "Accommodation & food services", "J": "Information & communication", "K": "Finance & insurance",
    "L": "Real estate", "M": "Professional, scientific & technical", "N": "Administrative & support services",
    "O": "Public administration & defence", "P": "Education", "Q": "Health & social work",
    "R": "Arts, entertainment & recreation", "S": "Other services", "T": "Households as employers",
    "U": "Extraterritorial organisations", "X": "Not classified",
}
SEX_CODES = {"F": "Female", "M": "Male", "_T": "Total", "SEX_F": "Female", "SEX_M": "Male", "SEX_T": "Total"}


def get(url: str, attempts: int = 3, **kwargs) -> requests.Response:
    """GET with retries on timeouts and connection errors (the World Bank API is sometimes very slow)."""
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(url, timeout=120, **kwargs)
            if not response.ok:
                # Leave out the query string: e-Stat requests carry the app ID in it.
                raise requests.HTTPError(f"HTTP {response.status_code} for {url}", response=response)
            return response
        except (requests.Timeout, requests.ConnectionError) as error:
            if attempt == attempts:
                raise
            print(f"  retry {attempt}/{attempts - 1} after {type(error).__name__}: {url}")
            time.sleep(15 * attempt)


def download(url: str, path: Path) -> Path:
    """Stream url to path, skipping the download if the file is already there."""
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    with requests.get(url, stream=True, timeout=300) as response:
        response.raise_for_status()
        with open(partial, "wb") as f:
            for chunk in response.iter_content(chunk_size=1 << 20):
                f.write(chunk)
    partial.rename(path)
    return path


def save_tidy(df: pd.DataFrame, name: str) -> Path:
    """Write df to data/processed/<name>.csv, where name includes the analysis folder, e.g. "5_mismatch/x"."""
    unknown = set(df["country"]) - set(COUNTRIES)
    if unknown:
        raise ValueError(f"{name}: country must be one of {COUNTRIES}, got {unknown}")
    path = PROCESSED / f"{name}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    df[TIDY_COLUMNS + [c for c in OPTIONAL_COLUMNS if c in df]].to_csv(path, index=False)
    print(f"wrote {path.relative_to(ROOT)} ({len(df):,} rows)")
    return path
