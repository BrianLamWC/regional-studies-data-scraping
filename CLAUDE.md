# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

Run everything from the repo root. There are no tests or linter.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # one-time setup
.venv/bin/python scripts/fetch_worldbank.py   # World Bank WDI for JPN/KOR/CHN; API is often slow. Reuses data/raw/worldbank/<code>_<country>.json; delete them to refresh
.venv/bin/python scripts/fetch_boj_tankan.py  # Bank of Japan Tankan employment conditions DI by industry
.venv/bin/python scripts/fetch_esri.py        # Cabinet Office national accounts: real value added, employment, hours by industry
.venv/bin/python scripts/fetch_un_wpp.py      # UN WPP 2024 population by sex × age for JPN/KOR/CHN (30 MB download, cached)
.venv/bin/python scripts/fetch_estat_hellowork.py  # Hello Work openings, applicants and ratios by occupation + national ratio since 1963 (needs .env key)
.venv/bin/python scripts/fetch_estat_lfs.py   # Labour Force Survey: employment by sex × age since 1953 and by industry since 2007, rates by sex × age (needs .env key)
.venv/bin/python scripts/fetch_oecd_korea.py  # Korea EAPS via OECD SDMX: employment by sex × age and ISIC section, rates by sex × age
.venv/bin/python scripts/fetch_enara_work24.py     # Korea job-centre openings, applications, ratio, placements (e-나라지표 1505)
.venv/bin/python scripts/fetch_nbs_yearbook.py     # China yearbook 2025 tables 4-1/4-2/4-6 (hand-transcribed) + 2025 communiqué + livelihood report
.venv/bin/python scripts/fetch_nbs_census.py       # China census 2010/2020 long form: employment by age × sex × industry, rates by age × sex
.venv/bin/python scripts/fetch_china_shortage_lists.py  # Beijing 2025 skilled-worker demand catalogue (PDF saved by hand)
.venv/bin/python scripts/parse_china_data_sheet.py # group's China data sheet: youth unemployment, Zhaopin, shortage rankings; run after the two fetch_nbs_* scripts
.venv/bin/python scripts/fetch_ilo.py         # ILO modelled estimates for JPN/KOR/CHN
.venv/bin/python scripts/make_charts.py       # Japan charts, charts/<analysis>/*.png, built only from data/processed/
.venv/bin/python scripts/make_job_change_slide.py  # three-country slides 4c, 4c1, 4c2 (population vs employment-rate effect); --table prints the numbers only
```

## Architecture

- **One `scripts/fetch_*.py` per source.** Each one downloads into `data/raw/<source>/` and writes its CSV into a folder of `data/processed/` named after the Group 2 analysis that uses it: `4_new_jobs/`, `5_mismatch/` or `background/` (constants `NEW_JOBS`, `MISMATCH`, `BACKGROUND` in `common.py`). `save_tidy` takes the folder as part of the name. The Labour Force Survey script splits its output across three files because its indicators serve different analyses. `make_charts.py` writes into the same folder names under `charts/`. All CSVs share the long layout defined in `scripts/common.py`: `country, source, indicator, sector, sector_en, level, period, value, unit`. New sources must use the same layout so the files stack.
  - `country`: `JPN` / `KOR` / `CHN` (`COUNTRIES` in `common.py`); `save_tidy` rejects anything else. Files from shared sources (ILO, UN, World Bank) hold all three, so `make_charts.py`'s `read()` keeps only Japan.
  - `level`: 0 = total, 1 = top-level sector, 2+ = sub-sector. Below level 1, `sector` is a `parent/child` path.
  - `period`: a year, `YYYYQn` for quarterly or `YYYY-MM` for monthly data.
  - `value` and `unit` are as published, so units differ by source (Japan LFS and China NBS in 10,000s, OECD and ILO in thousands).
  - The OECD and ILO files label sectors with ISIC Rev. 4 section letters (`ISIC4` in `common.py`). Every file with sex × age splits follows the Japan LFS file names (`*_employment`, `*_employment_rates`, `*_unemployment_rate`), so the countries stack.
  - Optional trailing `sex` and `age` columns (`OPTIONAL_COLUMNS` in `common.py`), written only by sources that split by them. `save_tidy` adds them when present.
- **Focus sectors** are the `FOCUS_ESRI` / `FOCUS_TANKAN` / `LFS_FOCUS` constants in `make_charts.py`. They are a proposal the group has not confirmed yet.
- **Chart names** start with the Group 2 analysis they serve, in suggested slide order: `4a1`–`4a2` and `4c` (#4 who got the new jobs; `4c1` and `4c2` are 4c's two parts as separate slides), `4b` (#4b who isn't working), `5a`–`5e` (#5 the mismatch map). Charts in `background/` have no number. Their titles are computed from the data, so check a title still holds when the data changes.
- **e-Stat:** the app ID goes in `.env` as `ESTAT_APP_ID` (gitignored).
  - Some statistics are not in the e-Stat database. `getStatsList` returns nothing for Hello Work (`00450222`), for example. Those are Excel files: find them with the `getDataCatalog` API (file catalogue), then download them.
  - The current Hello Work file is replaced monthly, so look it up by name and take the highest `statInfId`. Never hardcode its ID.
  - Hello Work's occupation classification changed between 2022 and 2023. The two files share a row order, which the script asserts before joining them.
  - `getDataCatalog` returns at most 100 datasets per page, so follow `NEXT_KEY`. A broad search word such as 長期時系列表 already returns more than 100.
  - The Hello Work national ratio (long-run table 3) covers all general jobs (一般, including temporary and seasonal), while the occupation tables cover regular jobs (常用). Keep them as separate indicators.
  - The Labour Force Survey is in the e-Stat database: `getStatsData` with `NEXT_KEY` paging. Raw cells are cached as `data/raw/estat/lfs_<id>.csv`, and the Japanese and English class names as `lfs_<id>_classes.csv`. Delete them to refresh.
  - In LFS table `0003007108`, code 04 非農林業 is an aggregate that nests 19 of the 20 sections, so the script drops it and lists the sections in `SECTIONS`. Below the all-industries level, ages above 64 come only as `65+`. Values are in 万人, and 2011 is missing.
- **Source quirks handled in code:**
  - The Tankan financial-institution series names lack the firm-size part, so take the industry from the end of the name.
  - ESRI sheets are parsed by locating the year row and NFKC-normalising the labels.
  - The ESRI files are the Dec 2025 rebase vintage. Never mix them with older downloads.
  - The BOJ asks API users to avoid high-frequency access, so the script sleeps between requests. It keeps no raw data, so it downloads everything on each run: don't rerun it just to change the output layout.
  - LFS table `0002060048` (employment by sex × age, from 1953) replaces the all-industries rows of `0003007108`. The script fails if the two disagree where they overlap.
  - Hello Work 2001–2012 come from an old `.xls` file (1999 occupation classification) with calendar-year totals. Counts are divided by 12 to match the later monthly averages. Only 職業計 joins across classifications. `fetch()` names files `.xls`/`.xlsx` by their content.
  - OECD SDMX keys need one dot per dimension. Korea's ISIC sections before 2013 are back-cast and sum to within 1.2% of the total.
  - The ILO API serves only the current edition (Nov. 2026). Years after 2025 are projections and are dropped. Ages 15+ and 15–24 appear under two age classifications with identical values; the script keeps one copy.
  - China's yearbook tables are images, so `fetch_nbs_yearbook.py` embeds hand transcriptions and checks them against the tables' totals. The 2010 census uses GB/T 4754-2002, renamed to 2017 section names in `SECTIONS_2002`. Census long-form values are 10% sample counts.
  - The group's China data sheet (`data/raw/group_sheet/data_china.csv`) is the only source for figures that live on blocked hosts or behind paywalls: monthly youth unemployment (press reports of the NBS release), Zhaopin × CASS CVs per opening, the national 2022 Q4 and Beijing 2025 Q4 shortage rankings, and 2025 secondary-industry employment (MOHRSS via CEIC, a constant in `fetch_nbs_yearbook.py`). `parse_china_data_sheet.py` fails if the sheet's official blocks stop matching the NBS outputs. Blocks are found by their title prefix, so a renamed title breaks the parse. Keep group members' names out of file and folder names: the repo is public.
  - Census rates divide long-form counts by long-form counts: 2020 = table 4-5 ÷ table 1-4 (single years summed into the same age groups); 2010 = table 4-2. The 2020 long form has no unemployment question.
  - Blocked hosts: the NBS data portal (data.stats.gov.cn, 403), mohrss.gov.cn (bot check) and the Beijing HRSS Bureau (403 for Python downloads). Don't spoof headers or otherwise work around them; ask the user to download in a browser.

## Project context

This is the data-collection side of a regional-studies group project, *"Fewer Workers, Different Problems: Demographic Decline in Japan, South Korea and China"* (Economics & Business).

**Research question:** As working-age populations and birth rates fall, how have Japan, South Korea and China been affected, how have they responded, and why do the impacts and responses differ?

The comparison rests on these points: all three countries have among the world's lowest fertility rates, but they are at different stages of ageing and economic development, and each faces a different main constraint (jobs vs. workers). The analysis looks at the number of working-age people, the share of them employed, output per worker, and policy responses.

**Example target variables** (the group compares these across all three countries, so keep definitions, units and time ranges comparable):
- Working-age population
- Annual births and deaths
- Sector-specific job openings
- GDP per capita
- Unemployment rate
- Employment by sector

**Sources named in the deck:**
- UN World Population Prospects
- National statistics offices and labour ministries:
  - Japan: e-Stat, MHLW
  - Korea: KOSIS, Ministry of Employment and Labor
  - China: NBS, MOHRSS
- ILO, World Bank (WBG) and OECD data
- Studies by the IMF, the Bank of Korea and KDI
- Government policy documents

**Scope of this repo: Group 2's data for Japan, Korea and China.** It was Japan-only until 2026-12-07, when plans changed and Brian took on the Korea and China rows of the group's source list as well. The literature review and the research design belong to other group members. Keep series comparable across the three countries (15–64 working age, calendar years, major industry divisions), and prefer the ILO files for like-for-like comparisons. The deck marks the country data work as "mostly policy," so the job covers policy responses as well as the numeric series.

**Group 2 (Jobs):** the group agenda and source sign-up sheet are PDFs in `misc/`, which is gitignored because they name group members. They split the project into three analysis groups. Brian is in Group 2 and now owns its rows for all three countries: #4 who got the new jobs (2015–2025, by age and sector), #4b who isn't working (employment rates by age and sex; Group 3 needs it) and #5 the mismatch map (shortage vs crowded occupations, unemployment vs openings over time).

**Undecided:** the group has not yet chosen the focus sectors. Extract every industry at the 大分類 level and each series back as far as it stays consistent. Trim later.

**`data-sources.md`** lists the sources by indicator (Japan in detail, then Korea, China and the cross-country sources, including the ones still waiting for a manual download), with e-Stat survey codes, the account and API-key requirements, citation rules, and the series breaks (the 2024 industry-classification revision and the Dec 2025 national accounts rebase). Check it before adding a new source, and update it when you verify or replace an entry.
