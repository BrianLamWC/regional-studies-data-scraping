# Labour-market data for Japan, Korea and China

This repo holds the data for Group 2 (Jobs) of the regional-studies group project *Fewer Workers, Different Problems: Demographic Decline in Japan, South Korea and China*. Each script downloads public statistics from one source and tidies them into a common CSV format. A chart script then draws the Japan charts.

## Quick start

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
# Japan
.venv/bin/python scripts/fetch_estat_lfs.py          # needs an e-Stat app ID, see below
.venv/bin/python scripts/fetch_estat_hellowork.py    # needs an e-Stat app ID, see below
.venv/bin/python scripts/fetch_boj_tankan.py
.venv/bin/python scripts/fetch_esri.py
# Korea
.venv/bin/python scripts/fetch_oecd_korea.py
.venv/bin/python scripts/fetch_enara_work24.py
# China
.venv/bin/python scripts/fetch_nbs_yearbook.py
.venv/bin/python scripts/fetch_nbs_census.py
.venv/bin/python scripts/fetch_china_shortage_lists.py   # needs the Beijing PDF saved by hand, see below
.venv/bin/python scripts/parse_china_data_sheet.py       # after the two fetch_nbs_* scripts, see below
# All three countries
.venv/bin/python scripts/fetch_ilo.py
.venv/bin/python scripts/fetch_un_wpp.py
.venv/bin/python scripts/fetch_worldbank.py
# Charts
.venv/bin/python scripts/make_charts.py              # Japan charts
.venv/bin/python scripts/make_job_change_slide.py    # three-country slides: job change 2015-2025, population vs employment-rate effect
```

The two `fetch_estat_*` scripts need a free e-Stat app ID. Register at [e-stat.go.jp](https://www.e-stat.go.jp/api/), then put the ID in a `.env` file in the repo root (it's gitignored):

```
ESTAT_APP_ID=your-app-id
```

The Beijing HRSS Bureau's server refuses scripted downloads. Open the [2025 catalogue PDF](https://rsj.beijing.gov.cn/xxgk/2024qt/202509/W020250912341854990184.pdf) in a browser and save it as `data/raw/beijing/skilled_worker_demand_catalogue_2025.pdf`.

`parse_china_data_sheet.py` reads the group's China data sheet, `data/raw/group_sheet/data_china.csv` (the Data_China sheet of the Subgroup 2 workbook, saved as CSV). It writes the figures no script can fetch: youth unemployment, the Zhaopin competition index and the shortage rankings. It also checks the rest of the sheet against the NBS files, so run `fetch_nbs_yearbook.py` and `fetch_nbs_census.py` first. When the sheet gets a new month, save the new CSV over the old one and rerun.

The scripts reuse files already in `data/raw/`, so reruns are quick. Delete a file there to download it again.

## What's in it

Processed data and charts are grouped by the Group 2 analysis they serve. The same folder names are used under `data/processed/` and `charts/`:

| Folder | Analysis | Data | Charts (Japan) |
|---|---|---|---|
| `4_new_jobs/` | #4 Who got the new jobs, #4b Who isn't working | Employment by age, sex and sector; participation, employment and NEET rates | `4a1` job change by age, `4a2` job change by sector and age, `4b` employment rate by age and sex |
| `5_mismatch/` | #5 Mismatch map | Job openings and applicants, shortage indicators, unemployment rates | `5a` openings vs applicants by occupation, `5b` openings per applicant over time, `5c`–`5d` Tankan staff shortages, `5e` unemployment vs openings |
| `background/` | Choosing the sectors and period; also used by Groups 1 and 3 | Population, GDP, national accounts | working-age population, employment change by industry, productivity growth |

Chart names start with the analysis they belong to (`4a1`, `4b`, `5a` …), in suggested slide order.

| Script | Source | Output in `data/processed/` | Covers |
|---|---|---|---|
| `fetch_estat_lfs.py` | Japan: MIC Labour Force Survey, via the e-Stat API | `4_new_jobs/estat_lfs_employment.csv`, `4_new_jobs/estat_lfs_employment_rates.csv`, `5_mismatch/estat_lfs_unemployment_rate.csv` | Employment by sex × age, 1953–2025, and by industry × sex × age, 2007–2025; participation, employment and unemployment rates by sex × age, 1953–2025 |
| `fetch_estat_hellowork.py` | Japan: MHLW Hello Work statistics, via e-Stat | `5_mismatch/estat_hellowork_by_occupation.csv` | Job openings, applicants and openings per applicant by occupation, 2001–2025; national openings per applicant, 1963–2025 |
| `fetch_boj_tankan.py` | Japan: Bank of Japan Tankan | `5_mismatch/boj_tankan_employment_di.csv` | Staff-shortage index (employment conditions DI) by industry, quarterly, 1974–2026 |
| `fetch_esri.py` | Japan: Cabinet Office ESRI national accounts (2020 base) | `background/esri_by_industry.csv` | Real value added, persons employed, employees and hours worked by industry, 1994–2024 |
| `fetch_oecd_korea.py` | Korea: Statistics Korea Economically Active Population Survey, via the OECD | `4_new_jobs/oecd_korea_lfs_employment.csv`, `4_new_jobs/oecd_korea_lfs_employment_rates.csv`, `5_mismatch/oecd_korea_lfs_unemployment_rate.csv` | Employment by sex × age, 2001–2025, and by ISIC section, 2004–2025; participation, employment and unemployment rates by sex × age, 2001–2025 |
| `fetch_enara_work24.py` | Korea: job-centre statistics (Work-Net/EIS), via e-나라지표 | `5_mismatch/enara_korea_work24.csv` | New job openings, new applications, their ratio, placements, 2001–2025 |
| `fetch_nbs_yearbook.py` | China: NBS Statistical Yearbook 2025, 2025 Statistical Communiqué and 2025 Social and Livelihood Statistical Report | `4_new_jobs/nbs_china_employment.csv`, `5_mismatch/nbs_china_unemployment.csv` | Employment by three strata, 2000–2025 (2025 secondary from MOHRSS via the group's data sheet); urban non-private units by sector, 2005–2024; labour force, urban/rural employment, registered and surveyed unemployment, 2020–2025 |
| `fetch_nbs_census.py` | China: 2010 and 2020 population census, long form | `4_new_jobs/nbs_china_census_employment.csv`, `4_new_jobs/nbs_china_census_employment_rates.csv`, `5_mismatch/nbs_china_census_unemployment_rate.csv` | Employment by age × sex × industry (10% sample counts) and employment rate by age × sex, 2010 and 2020; participation and unemployment rates by age × sex, 2010 |
| `fetch_china_shortage_lists.py` | China: Beijing HRSS Bureau 2025 skilled-worker demand catalogue | `5_mismatch/china_shortage_lists.csv` | Urgency rating and median salary for 73 shortage occupations, 2025 |
| `parse_china_data_sheet.py` | China: the group's data sheet (press reports of NBS, MOHRSS, Beijing HRSS and Zhaopin × CASS figures) | `5_mismatch/china_youth_unemployment.csv`, `5_mismatch/china_zhaopin_competition.csv`, `5_mismatch/china_shortage_rankings.csv` | Unemployment rate of 16–24-year-olds not in school, monthly, Dec 2023–Oct 2026; CVs per opening by occupation and city tier, Jan–Oct 2025; the 100 occupations most short of workers (national 2022 Q4, Beijing 2025 Q4) by category, with the top 10 |
| `fetch_ilo.py` | ILO modelled estimates (Nov. 2026 edition) | `4_new_jobs/ilo_employment.csv`, `4_new_jobs/ilo_employment_rates.csv`, `5_mismatch/ilo_unemployment_rate.csv` | All three countries on common definitions: employment by sex × age, sector and occupation; participation, employment, NEET and unemployment rates, 1991–2025 |
| `fetch_un_wpp.py` | UN World Population Prospects 2024 | `background/un_wpp_population.csv` | Population by sex × 5-year age group, working-age population and share, 1950–2100 |
| `fetch_worldbank.py` | World Bank WDI | `background/worldbank.csv` | GDP per capita and per worker (PPP), unemployment, fertility, employment shares, 1960–2025. A stand-in for subgroup 1's GDP and employment files |
| `make_charts.py` | the Japan rows of the files above | `charts/<folder>/*.png` | The charts listed above |
| `make_job_change_slide.py` | Japan LFS, Korea OECD, China ILO + census, UN WPP files above | `charts/4_new_jobs/4c_job_change_population_vs_rate.png` and `.csv`, `4c1_job_change_effects_all_ages.png`, `4c2_job_change_by_age_group.png` | Change in employment 2015–2025 split into population and employment-rate effects, all ages and by 15–29 / 30–59 / 60+: both parts on one slide (4c) or one part per slide (4c1, 4c2; 4c2 shows each age group's change and the all-ages net change as a % of the country's 2015 employment, on one scale). 4c1 and 4c2 are drawn without title, subtitle or source, which the script prints for the slide. China's age split inside the ILO's bands uses the census age profile |

Every CSV has the same columns, so the files can be stacked:

| Column | Meaning |
|---|---|
| `country` | `JPN`, `KOR` or `CHN` (ISO 3166 alpha-3) |
| `source` | Publisher and table |
| `indicator` | What is measured |
| `sector`, `sector_en` | Industry or occupation in the source's language and in English. Below the top level it's a `parent/child` path. The OECD and ILO files use ISIC section letters (`C`, `Q` …) |
| `level` | 0 = total, 1 = top-level sector, 2+ = sub-sector |
| `period` | Year, `YYYYQn` for quarterly data, or `YYYY-MM` for monthly data |
| `value`, `unit` | The number and its unit, as published |
| `sex`, `age` | Only in files that split by them: `Total` / `Male` / `Female`, and age groups such as `15-19`, `70+`, `15-64` |

## Things to know before using the data

- **Units, ages and timing differ between countries.**
  - Units: values are as published, so Japan's Labour Force Survey and China's yearbook report 10,000s, while Korea's figures (via the OECD) and the ILO's are in thousands. Check `unit` before comparing.
  - Age floors: Japan and Korea count people aged 15+, China's census 16+.
  - Timing: China's employment figures are year-end, while Japan's and Korea's are annual averages.
- **For like-for-like comparisons, use the ILO files.** They put the three countries on common definitions. Their levels differ a little from the national figures (Japan's 2025 employment: 67.4m in the ILO data, 68.3m in the LFS), and China's detail is largely modelled.
- **Job-centre data covers only public job centres**, so compare trends, not levels.
  - Japan's ratio divides active openings by active applicants (stocks). Korea's divides new openings by new applications over the year (flows).
  - Hello Work's occupation classification changed in 2013 and in 2023. Only the all-occupations total runs through from 2001.
  - Japan's national ratio covers all general jobs (including temporary and seasonal), so it runs above the occupation tables' regular-jobs total: 1.22 vs 1.12 in 2025.
- **Japan's Labour Force Survey** reports employment in 10,000s.
  - 2015 onward is one consistent series, back-revised to the 2020 census. 2011 is missing (earthquake).
  - Below the all-industries level, ages above 64 come only as `65+`.
  - The new industry classification starts with January 2026 data, so a 2026 annual figure won't line up without bridging.
- **China's yearbook tables are hand transcriptions** of images, checked against the tables' own totals. The census long form counts a 10% sample, so use its shares and rates, not its levels. The 2020 census was taken during the pandemic (November 2020), which deepens the fall in employment rates since 2010.
- **China has no official job-openings data.** The youth unemployment, Zhaopin and shortage-ranking files come from press reports of the original releases; each row's `source` names the outlet. Label them as estimates. China's 2025 secondary-industry employment (MOHRSS via CEIC) couldn't be checked against the original.
- **National accounts** moved to a 2020 base in December 2025, which changed the levels. Don't mix these figures with ones downloaded before then.
- **The Tankan** has no health & social work industry. Use the Hello Work care figures for that sector.

[`data-sources.md`](data-sources.md) has the full source list, the sources that still need a manual download, access rules and series breaks.

## Citing the data

- e-Stat (Hello Work, Labour Force Survey): 出典：政府統計の総合窓口(e-Stat)（https://www.e-stat.go.jp/）. Say that figures were processed where you calculated ratios or growth rates.
- Bank of Japan, Tankan.
- Cabinet Office, Economic and Social Research Institute, Annual Report on National Accounts.
- Statistics Korea, Economically Active Population Survey (via OECD Data Explorer).
- Ministry of Employment and Labor (Korea), job-centre statistics, via e-나라지표.
- National Bureau of Statistics of China, China Statistical Yearbook 2025; Statistical Communiqué on the 2025 National Economic and Social Development; 2025 Social and Livelihood Statistical Report; 2010 and 2020 Population Census.
- Beijing Municipal Human Resources and Social Security Bureau, 北京市新质生产力人力资源开发目录（2025年版）; Q4 2025 public employment service market analysis.
- Press-reported figures: cite the original release and the outlet in the row's `source` (e.g. "NBS, via Reuters, 18 Mar 2024"; "Zhaopin and CASS, 2025 HR Market Trend Analysis Report, via Caixin").
- ILO, ILO modelled estimates (ILOEST), November 2026, ILOSTAT.
- United Nations, World Population Prospects 2024.
- World Bank, World Development Indicators.
