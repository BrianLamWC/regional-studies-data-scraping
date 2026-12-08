"""UN World Population Prospects 2024: population by sex and 5-year age group for Japan, Korea and China, 1950-2100.

One CSV download, no token. Years after 2023 are the medium-variant projection. Writes total and working-age
(15-64) population, the working-age share, and population by sex x 5-year age group (the denominator for
employment rates and for splitting job growth into population and employment-rate effects).
"""
import pandas as pd

from common import BACKGROUND, CHINA, JAPAN, KOREA, RAW, download, save_tidy

URL = ("https://population.un.org/wpp/assets/Excel%20Files/1_Indicator%20(Standard)/CSV_FILES/"
       "WPP2024_PopulationByAge5GroupSex_Medium.csv.gz")
LOCATIONS = {392: JAPAN, 410: KOREA, 156: CHINA}  # UN M49 codes; 410 = Republic of Korea
LAST_ESTIMATE_YEAR = 2023  # later years are the medium-variant projection
UNIT = "thousand persons"


def main() -> None:
    path = download(URL, RAW / "un" / "WPP2024_PopulationByAge5GroupSex_Medium.csv.gz")
    columns = ["LocID", "Variant", "Time", "AgeGrp", "AgeGrpStart", "PopMale", "PopFemale", "PopTotal"]
    raw = pd.concat(chunk[chunk.LocID.isin(LOCATIONS)]
                    for chunk in pd.read_csv(path, usecols=columns, chunksize=500_000))
    raw["country"] = raw.LocID.map(LOCATIONS)
    print(f"rows: {len(raw):,}, variants {raw.Variant.unique().tolist()}, years {raw.Time.min()}-{raw.Time.max()}")

    by_age = raw.melt(id_vars=["country", "Time", "AgeGrp", "AgeGrpStart"], value_vars=["PopTotal", "PopMale", "PopFemale"],
                      var_name="sex", value_name="value")
    by_age["sex"] = by_age.sex.map({"PopTotal": "Total", "PopMale": "Male", "PopFemale": "Female"})
    frames = [by_age.assign(indicator="Population", unit=UNIT, age=by_age.AgeGrp)]

    keys = ["country", "Time", "sex"]
    total = by_age.groupby(keys).value.sum()
    working = by_age[by_age.AgeGrpStart.between(15, 60)].groupby(keys).value.sum()
    older = by_age[by_age.AgeGrpStart >= 65].groupby(keys).value.sum()
    for indicator, unit, age, series in [
        ("Population", UNIT, "Total", total),
        ("Population", UNIT, "15-64", working),
        ("Population", UNIT, "65+", older),
        ("Working-age population share", "% of total population", "15-64", working / total * 100),
    ]:
        frames.append(series.rename("value").reset_index().assign(indicator=indicator, unit=unit, age=age))

    df = pd.concat(frames, ignore_index=True).rename(columns={"Time": "period"})
    df["source"] = df.period.map(lambda y: "UN WPP 2024 estimate" if y <= LAST_ESTIMATE_YEAR else "UN WPP 2024 medium projection")
    df["sector"], df["sector_en"], df["level"] = "Total", "Total", 0
    check(df)
    save_tidy(df.sort_values(["country", "indicator", "sex", "age", "period"]), f"{BACKGROUND}/un_wpp_population")


def check(df: pd.DataFrame) -> None:
    pop = df[df.indicator == "Population"].set_index(["country", "period", "sex", "age"]).value
    gap = pop.xs("Male", level="sex") + pop.xs("Female", level="sex") - pop.xs("Total", level="sex")
    if gap.abs().max() > 0.01:  # values are thousands rounded to 3 decimals
        raise RuntimeError(f"men + women differ from the total by up to {gap.abs().max():.3f} thousand")
    for country in LOCATIONS.values():
        if (country, 2023, "Total", "15-64") not in pop:
            raise RuntimeError(f"no 2023 working-age population for {country}")


if __name__ == "__main__":
    main()
