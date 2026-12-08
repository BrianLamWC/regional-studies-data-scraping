# Data sources and access requirements

The Japan sources were checked on 2026-11-07 and the Group 2 Japan section on 2026-11-24. The Korea, China and cross-country sources were checked on 2026-12-07. ✅ = confirmed against the official page, code or API. ⚠️ = not confirmed this session.

## Group 2 (Jobs): Japan data

The group agenda (`misc/Agenda Idea.pdf`) and the source sign-up sheet (`misc/Work log.pdf`) split the project into three analysis groups. Brian is in Group 2 and covers the Japan rows of analyses #4, #4b and #5. The table IDs below are e-Stat `statsDataId`s for `getStatsData` ✅. All rows were collected on 2026-11-24.

| Analysis | Data | Source | Collected by | Chart |
|---|---|---|---|---|
| #4 Who got the new jobs (2015–2025, by age and sector) | Employment by industry × sex × age | 労働力調査 table `0003007108` 年齢階級，産業別就業者数, annual 2007–2025 ✅. The all-industries rows come from table `0002060048` (employment by sex × age, 1953–2025), which matches `0003007108` exactly where the two overlap ✅ | `fetch_estat_lfs.py` | 4a1, 4a2 |
| #4b Who isn't working (today, by age and sex) | Participation, employment and unemployment rates by sex × age | 労働力調査 table `0002060049`, annual 1953–2025 ✅ | `fetch_estat_lfs.py` | 4b |
| #5 Mismatch: shortage and crowded sides | Active openings, active applicants and their ratio by occupation | Hello Work long-run table 21 (sheets 21-2, 21-4, 21-7), 2013–2025 ✅. Long-run table 11-2 (1999 occupation classification) gives 2001–2012 ✅ | `fetch_estat_hellowork.py` | 5a, 5b |
| #5 Unemployment vs openings over time | Unemployment rate | 労働力調査 table `0002060049` (annual). A monthly version is table `0002060004`, not fetched ✅ | `fetch_estat_lfs.py` | 5e |
| #5 Unemployment vs openings over time | National openings-to-applicants ratio | Hello Work long-run table 3 `長期時系列表_3_有効求人倍率（実数、季節調整値）`, annual average 1963–2025 ✅ | `fetch_estat_hellowork.py` | 5e |

Notes:
- **Labour Force Survey:** 2015–2025 is one consistent series: the e-Stat table is back-revised to the 2020-census population benchmark (2021 employment = 67.13m, not the originally published 66.67m) ✅. It all uses the old (13th) industry classification. The 2024 classification starts with January 2026 data, so don't append 2026 without bridging. 2011 is missing. Below the all-industries level, ages above 64 come only as 65+ ✅.
- **Hello Work 2001–2012:** the 1999 occupation groups don't map onto the 2011 groups, so only the all-occupations total (職業計) runs through. The 2001–2012 file gives calendar-year totals, so the script divides the counts by 12 to match the later files' monthly averages. That joins smoothly: the ratio is 0.72 in 2012 and 0.83 in 2013 ✅.
- **Hello Work national ratio:** covers all general jobs (一般, including temporary and seasonal), so it runs above the occupation tables' regular-jobs (常用) total: 1.22 vs 1.12 in 2025 ✅.
- **Skip the work log's CEIC row:** CEIC is a paid database, and the same occupation ratios come free from the official Hello Work files. The JIL tables aren't needed either, since long-run table 3 gives the national ratio. The JIL prefecture ratios are optional and only useful for local examples.

Still open:
- Agree a shared format for chart 5e across the three countries. Korea's job-centre ratio divides flows (new openings ÷ new applications), while Japan's divides stocks (active openings ÷ active applicants). See the next section.

Japan rows that belong to other groups and had no owner on 2026-11-24:
- Vital Statistics births and marriages by mother's age (Group 1, #8)
- Report on Internal Migration (Group 1, #12)
- The pension valuation and the Children's Future Strategy documents (Group 3, #6 and #13)

## Group 2 (Jobs): Korea, China and cross-country data

Plans changed on 2026-12-07: this repo now also collects the Korea and China rows and the shared sources from the group's source list. Everything below was checked and collected on 2026-12-07.

| Country | Data | Source | Collected by | Status |
|---|---|---|---|---|
| Korea | Employment by sex × age; participation, employment and unemployment rates by sex × age, 2001–2025 | Statistics Korea Economically Active Population Survey, via OECD `DSD_LFS@DF_LFS` and `DSD_LFS@DF_LFS_INDIC` ✅. 2024 employment of 28,576 thousand matches KOSIS ✅ | `fetch_oecd_korea.py` | ✅ |
| Korea | Employment by ISIC Rev. 4 section and sex, 2004–2025 | OECD `DSD_ALFS@DF_ALFS_EMP_ISIC` ✅. KSIC 10 from 2013; 2004–2012 are back-cast and sum to within 1.2% of the total | `fetch_oecd_korea.py` | ✅ |
| Korea | Job-centre new openings, new applications, their ratio, placements and placement rate, 2001–2025 | Ministry of Employment and Labor, Work-Net/EIS, via e-나라지표 indicator 1505 ✅ | `fetch_enara_work24.py` | ✅ |
| China | Employment by three strata 2000–2024 (table 4-2); labour force, urban/rural employment, registered and surveyed unemployment 2020–2024 (4-1); urban non-private units by sector 2005, 2010, 2015–2024 (4-6) | China Statistical Yearbook 2025 ✅. Published only as images, so transcribed by hand | `fetch_nbs_yearbook.py` | ✅ |
| China | 2025: employment, urban employment, new urban jobs, migrant workers, surveyed unemployment | 2025 Statistical Communiqué, 28 Feb 2026 ✅ | `fetch_nbs_yearbook.py` | ✅ |
| China | 2025 employment by three strata | Tertiary: NBS 2025 Social and Livelihood Statistical Report, 30 Oct 2026 ✅ (35,798万, 49.4%). Secondary: MOHRSS figure via CEIC (205.76m), from the group's data sheet ⚠️ (the MOHRSS bulletin and CEIC can't be checked by script). Primary: the remainder | `fetch_nbs_yearbook.py` | ✅ Tertiary; ⚠️ secondary and primary |
| China | Employment by age × sex × industry section and division, 2010 and 2020 | Census long form, table 4-5 ✅ (2020 as .xls, 2010 as HTML) | `fetch_nbs_census.py` | ✅ |
| China | Employment rate by age × sex, 2010 and 2020; participation and unemployment rates, 2010 | Census long form: 2020 table 4-5 ÷ table 1-4 (population) ✅; 2010 table 4-2 (activity status) ✅. The 2020 long form has no unemployment question | `fetch_nbs_census.py` | ✅ Computed rates. They match the group's data sheet |
| China | Urban unemployment rate, 16–24 excluding students, monthly, Dec 2023–Oct 2026 | NBS posts it only on its data portal (HTTP 403 for scripts) ✅. Taken from the group's data sheet, where each month comes from a press report of the NBS release (outlet in the `source` column). Spot-checked: Dec 2023–Dec 2025 and Mar–Apr 2026 match press reports ✅ | `parse_china_data_sheet.py` | ✅ Press-reported. The 25–29 and 30–59 rates aren't in the sheet |
| China | MOHRSS 2025 statistical bulletin | mohrss.gov.cn only (a bot check blocks scripts); no copy found on gov.cn ✅ | — | Not needed: the group used only its 2025 secondary-industry figure (row above) |
| China (unofficial) | Beijing 2025 skilled-worker demand catalogue: 73 occupations with urgency rating and median salary | Beijing HRSS Bureau, 北京市新质生产力人力资源开发目录（2025年版） part 2, Sept 2025 ✅ | `fetch_china_shortage_lists.py` | ✅ The server refuses scripted downloads (403), so the PDF is saved by hand |
| China (unofficial) | National "最缺工" 100 occupations, 2022 Q4: count by occupation category and the top 10 | MOHRSS list via the press: categories 41/30/23 from Xinhua, 20 Jan 2023 ✅; top 10 from Liberty Times, 19 Jan 2023 ✅. The full 100 aren't in the press | `parse_china_data_sheet.py` | ✅ Press-reported |
| China (unofficial) | Beijing 100 occupations most short of workers and most sought by jobseekers, 2025 Q4: count by category and the top 10 | Beijing HRSS Bureau, Q4 2025 public employment service market analysis (Apr 2026), tables 1–2, from the group's data sheet ⚠️ | `parse_china_data_sheet.py` | ⚠️ Not checked: the PDF refuses scripted downloads. Save it by hand to check |
| China (unofficial) | CVs per job opening on Zhaopin by occupation and city tier, Jan–Oct 2025 | Zhaopin × CASS Institute of Population and Labor Economics, 2025年人力资源市场趋势分析报告 (Apr 2026), via the press. 工劳网 (laborinfocn2.com) and 潮新闻 carry the figures ✅; Caixin's summary confirms 59, 248, 92 and 8 ✅. The report file isn't public | `parse_china_data_sheet.py` | ✅ Press-reported. By occupation, not by sector |
| All three | Employment by sex × age, ISIC section, broad sector and ISCO occupation; participation, employment, NEET and unemployment rates, 1991–2025 | ILO modelled estimates via the ILOSTAT API, **Nov. 2026 edition** ✅. The API serves only the current edition, so the Nov. 2025 edition named in the source list is no longer available | `fetch_ilo.py` | ✅ |
| All three | Population by sex × 5-year age, 1950–2100 | UN WPP 2024 ✅ | `fetch_un_wpp.py` | ✅ |
| All three | GDP, GDP per capita and per worker (PPP), employment shares by broad sector | World Bank WDI ✅, standing in for subgroup 1's GDP and employment files | `fetch_worldbank.py` | ✅ Stand-in |

Comparability notes:
- **Units and timing differ.**
  - Units: Japan's Labour Force Survey reports 10,000s, Korea's figures (via the OECD) are in thousands, and China's yearbook reports 10,000s.
  - Age floors: Japan and Korea count people aged 15+, China's census 16+.
  - Timing: China's employment is a year-end figure, while Japan's and Korea's are annual averages.
- **Job-centre ratios measure different things.** Korea's ratio divides flows: new openings ÷ new applications over the year. Japan's headline ratio divides stocks: active openings ÷ active applicants. Compare trends, not levels.
- **ILO 2025 levels differ from the national figures.** Japan is 67.4m in the ILO data against 68.3m in the LFS, Korea 29.1m against 28.8m, and China 728.7m against 725.0m from NBS (year-end). The ILO harmonises definitions and models the latest year, so use the national files for levels and the ILO for cross-country comparison. The ILO's detail for China is largely model-based.
- **The China census long form is a 10% sample**, so use its shares, not its levels. The 2010 census used GB/T 4754-2002 and 2020 used GB/T 4754-2017; the script renames the 2010 sections to their 2017 names. Divisions keep each year's own names.
- **The China yearbook tables are hand transcriptions**, so the script checks them against the tables' own totals:
  - The three strata sum to the total within ±2.
  - Each stratum's share matches the printed composition within 0.1 points.
  - Urban + rural = employed.
  - The 4-6 sectors sum to their total within ±1.5.
  - The totals agree across tables 4-1, 4-2 and 4-6.
  The images are kept in `data/raw/nbs/yearbook2025/` for proofreading.
- **The group's China data sheet** (`data/raw/group_sheet/data_china.csv`, the Data_China sheet of the Subgroup 2 workbook) compiles NBS tables and press reports, naming the source of each block. `parse_china_data_sheet.py` checks the blocks that repeat official tables against this repo's outputs and fails on any difference. They all match: employment by stratum 2015–2025, the 2020 census employed by age and sex, and employment rates from the census population tables. It writes out the press-reported blocks. Label those as estimates on slides.
- **China's census employment rates fell between 2010 and 2020** (16+: 68.9% → 58.2%). Part of the fall is real: more people in education, an older population. But the 2020 census was taken in November 2020, during the pandemic, so don't read the whole drop as a trend.
- **WDI has no manufacturing value-added growth series for China.**

## Recommendation: extract broadly now, choose sector and period later

Written for the Nov 13 meeting. The group agenda now sets a period for each analysis (for example 1995–2025 for #3a and 2015–2025 for #4), so read the window and sector proposal below as background.

Extracting more sectors or years costs almost nothing, and these tables are small. What constrains the choice is **series breaks**, not volume. So:

1. **Pull every industry at the broadest level** (大分類, the major industry divisions, about 20 industries). The Statistics Bureau says this level connects across the 2024 industry-classification revision with little disruption ✅. Narrow down later.
2. **Pull each series back as far as it stays consistent**, then trim to the agreed window.
3. **Proposed window for the Nov 13 meeting:** 1995 to latest, annual. Japan's working-age population (15–64) **peaked in 1995** at 87.5m and has since fallen 17.1% to 72.5m (2025) ✅ (World Bank). If the group wants one window for all three countries, 1990 to latest covers Korea's peak (2018) and China's (2015) as well. Use annual frequency as the common base, because GDP by industry is annual only.
4. **Choosing focus sectors (proposal):** pick 3–4 where shortage data and Japan's policy response overlap: **construction, medical and welfare (care), transport and logistics, accommodation and food service, manufacturing**. Two reasons:
   - These show up in labour-shortage measures and among the fields of the Specified Skilled Worker (特定技能) visa.
   - They match standard international (ISIC) industry sections, so the Korea and China teams can line up with them.

   Confirm the choice with the shortage indicators below (the Bank of Japan Tankan and 労働経済動向調査) before locking it in.

## Access requirements

| Source | Account or key? | Format | Other limits |
|---|---|---|---|
| **e-Stat** website (most MIC and MHLW surveys) | None to browse and download ✅ | CSV / Excel per table | Mostly Japanese |
| **e-Stat API** | **Yes: free e-Stat user account, then an appId per application** ✅. An unpublished app can use the URL `http://test.localhost/` ✅ | JSON / XML / CSV | 100,000 records per request by default; page with `NEXT_KEY` → `startPosition` ✅. `lang=E` returns English labels ✅. Credit required if you publish an app ✅ |
| **Cabinet Office ESRI** national accounts | None | **Excel only** ✅ | Annual only. Revised to a 2020 base in Dec 2025 ✅ (see pitfalls) |
| **Bank of Japan** time-series site (Tankan) | No key mentioned in the BOJ's API usage notes ✅ | API (since 18 Feb 2026 ✅) or download | No high-frequency access ✅. If you *publish* a service using the API, show the BOJ's credit line and notify post.rsd17@boj.or.jp ✅ |
| **MHLW** website | None | Excel / PDF | Japanese only |
| **World Bank WDI** (Japan, international definitions) | None ✅ | JSON API | Japan's sector series ends at 2024 ✅ |
| **UN World Population Prospects** | CSV: none ✅. API: **free token requested by email**; data endpoints return HTTP 401 without it ✅ | CSV / API | The CSVs are enough, so you can skip the token |
| **OECD Data Explorer** SDMX API (Korea) | None ✅ | CSV (`Accept: application/vnd.sdmx.data+csv`) ✅ | Keys need one dot per dimension, or the API answers "Not enough key values" ✅ |
| **ILOSTAT** API (`rplumber.ilo.org`) | None ✅ | CSV ✅ | Only the current edition; deprecated IDs return HTTP 400 ✅ |
| **e-나라지표** (index.go.kr) | None ✅ | HTML table (`showStblGams3.do`) ✅ | Korean labels |
| **stats.gov.cn** (yearbook, census, communiqué) | None ✅ | Yearbook: images only; census 2020: .xls; census 2010: HTML; communiqué: HTML ✅ | Large pages download slowly |
| **NBS data portal** (data.stats.gov.cn) | — | — | Blocks scripted access (HTTP 403) ✅. Export by hand in a browser |
| **MOHRSS** (mohrss.gov.cn) | — | — | A bot check blocks scripts ✅. Download by hand |
| **Beijing HRSS Bureau** (rsj.beijing.gov.cn) | None ✅ | PDF (text) ✅ | Refuses Python downloads (HTTP 403) ✅. Save the PDF by hand |
| Individual-level survey microdata | **Formal application** under the Statistics Act (academic purpose, institutional affiliation) | — | Takes weeks. **Not needed** for this project's aggregate tables |

**Citation (e-Stat and other government data):** the terms follow the government standard terms of use v2.0 and are CC BY 4.0-compatible ✅. Cite as `出典：政府統計の総合窓口(e-Stat)（https://www.e-stat.go.jp/）`, and say when you've edited or processed the figures ✅.

**e-Stat appId:** registered and stored in `.env` as `ESTAT_APP_ID` (gitignored).

## Sources by indicator

| Indicator | Source (e-Stat 政府統計コード) | Frequency | Notes |
|---|---|---|---|
| Working-age population | 人口推計 Population Estimates (`00200524`) ✅ | monthly / annual (Oct 1) | 国勢調査 Census (`00200521`) ✅ for 5-yearly benchmarks |
| Births and deaths | 人口動態調査 Vital Statistics (`00450011`) ✅ | monthly / annual | |
| Unemployment | 労働力調査 Labour Force Survey (`00200531`) ✅ | monthly | By sex and age: table `0002060004` (monthly, from 1968) and `0002060049` (annual, from 1953) ✅. The LFS Excel tables stopped with the October 2025 release, so use the e-Stat API |
| Employment by sector | 労働力調査 (`00200531`) ✅; 就業構造基本調査 Employment Status Survey (`00200532`) ✅ | monthly; every 5 years | Labour Force Survey switched to the 2024 classification from January 2026 data ✅. By age, sex and industry: table `0003007108` (annual, 2007–2025) ✅ |
| Job openings by sector | 一般職業紹介状況 Employment Referrals (`00450222`) ✅ | monthly | **Not in the e-Stat database**: Excel files only, found through the `getDataCatalog` API ✅. The occupation tables (long-run table 21) give openings and openings-per-applicant from 2013, with jobseeker and placement sheets in the same files ✅. The occupation classification changed between 2022 and 2023 ✅. Industry tables (long-run table 20) start April 2024 on the new industry classification. **Hello Work (public employment office) listings only** |
| Unfilled vacancies by sector | 雇用動向調査 Employment Trend Survey (`00450073`) ✅ | semi-annual | 未充足求人数 tables ✅ |
| Labour shortage by sector | 労働経済動向調査 (`00450072`) ✅; **BOJ Tankan 雇用人員判断DI** (employment conditions DI) by industry ✅ | quarterly | Tankan: share of firms reporting "excessive" staff minus share reporting "insufficient" ✅ |
| Economic growth by sector | 国民経済計算 National Accounts, ESRI (`00100409`) ✅: 経済活動別国内総生産, real / nominal / deflator ✅ | annual (calendar year) | Excel from esri.cao.go.jp ✅. Start year is in the files ⚠️ |
| GDP per working-age person | Compute: real GDP ÷ population aged 15–64 | annual | For cross-country comparison, use World Bank `NY.GDP.MKTP.PP.KD / SP.POP.1564.TO` ✅: Japan 2025 = **82,160** (constant 2021 PPP $) |
| Foreign residents by status (incl. 特定技能) | 在留外国人統計 (`00250012`) ✅ | semi-annual | Measures the immigration policy response |
| Foreign workers by industry | MHLW 外国人雇用状況 届出状況 (employer reports on foreign workers) ⚠️ | annual (end of October) | |
| Specified Skilled Worker residents by field | Immigration Services Agency (moj.go.jp/isa) ⚠️ | semi-annual (per press coverage) | The official page didn't load for automated fetching |
| Population projections | IPSS 将来推計人口 ⚠️ | ~5-yearly | |

### Policy documents (the deck calls the data work "mostly policy")

All are free public web pages or PDFs, mostly in Japanese. None were checked individually this session ⚠️.
- **Fertility and children:** Children and Families Agency (こども家庭庁): こども未来戦略 (2023), こども白書 (annual)
- **Labour:** MHLW 労働経済白書 (White Paper on the Labour Economy, annual, with English summary)
- **Immigration:** Immigration Services Agency: the Specified Skilled Worker (特定技能) system, intake caps by field, and the 育成就労 system replacing the Technical Intern Training programme
- **Legislation:** e-Gov 法令検索 (e.g. 高年齢者雇用安定法, the act on employment of older workers)

## Pitfalls (Japan)

- **Industry classification revision (14th):** in force from April 2024 ✅. Each survey switches at its own time: the Labour Force Survey from January 2026 data ✅, and the Monthly Labour Survey had not switched yet when MHLW wrote its plan ✅. Stay at the 大分類 level to bridge the break.
- **National accounts 2020-base revision (Dec 2025)** ✅: levels changed (2020 nominal GDP ¥539.6tn → ¥554.1tn). Download every year from the **same vintage** and never mix with figures saved before Dec 2025.
- **Fiscal vs calendar year:** ESRI publishes both 年度 (Apr–Mar) and 暦年. Use 暦年 (calendar year) to match the World Bank and the other countries.
- **Hello Work coverage:** excludes private job sites. Compare trends, not levels.

## Sources

- e-Stat survey pages: `https://www.e-stat.go.jp/statistics/<code>`; API guide: <https://www.e-stat.go.jp/api/api-info/api-guide>; API spec: <https://www.e-stat.go.jp/api/api-info/e-stat-manual3-0>; terms: <https://www.e-stat.go.jp/terms-of-use>
- ESRI 2024 annual national accounts (2020 base): <https://www.esri.cao.go.jp/jp/sna/data/data_list/kakuhou/files/2024/2024_kaku_top.html>; 2020-base revision: <https://www.esri.cao.go.jp/jp/sna/seibi/kouhou/2020kijun.html>
- BOJ API notice: <https://www.boj.or.jp/statistics/outline/notice_2026/not260218a.htm>; usage notes: <https://www.stat-search.boj.or.jp/info/api_notice.pdf>
- Industry classification revision: <https://www.soumu.go.jp/menu_news/s-news/01toukatsu01_02000212.html>; Labour Force Survey switch: <https://www.stat.go.jp/data/roudou/pdf/260130.pdf>; Monthly Labour Survey plan: <https://www.mhlw.go.jp/content/10700000/001729990.pdf>
- World Bank API: <https://api.worldbank.org/v2/>; UN WPP Data Portal API: <https://population.un.org/dataportalapi/api/v1/>
- Specified Skilled Worker totals (press): <https://www.nippon.com/ja/japan-data/h02750/>
- OECD SDMX API: <https://sdmx.oecd.org/public/rest/>; ILOSTAT API: <https://rplumber.ilo.org/>; e-나라지표 1505: <https://www.index.go.kr/unity/potal/main/EachDtlPageDetail.do?idx_cd=1505>
- China Statistical Yearbook 2025: <https://www.stats.gov.cn/sj/ndsj/2025/indexeh.htm>; 2025 communiqué: <https://www.stats.gov.cn/sj/zxfb/202602/t20260228_1962662.html>; census yearbooks: <https://www.stats.gov.cn/sj/pcsj/rkpc/7rp/indexch.htm> (2020), <https://www.stats.gov.cn/sj/pcsj/rkpc/6rp/indexch.htm> (2010)
- NBS note on the age-group unemployment rates (Jan 2024): <https://www.stats.gov.cn/sj/zxfb/202401/t20240117_1946641.html>
- NBS 2025 Social and Livelihood Statistical Report: <https://www.stats.gov.cn/sj/zxfb/202610/t20261030_1965711.html>
- Beijing 2025 catalogue PDF: <https://rsj.beijing.gov.cn/xxgk/2024qt/202509/W020250912341854990184.pdf>; Beijing Q4 2025 market analysis PDF: <https://rsj.beijing.gov.cn/xxgk/sjfbsj/gqfx/202604/P020260422653016463677.pdf>
- MOHRSS 2022 Q4 shortage list: Xinhua (categories) <https://www.news.cn/politics/2023-01/20/c_1129303166.htm>; Liberty Times (top 10) <https://news.ltn.com.tw/news/world/breakingnews/4189550>
- Zhaopin × CASS 2025 report: 工劳网 <https://search.laborinfocn2.com/articles/98140>; 潮新闻 <https://tidenews.com.cn/news.html?id=3417299>; Caixin <https://www.caixinglobal.com/2026-04-10/chinas-labor-market-faces-severe-structural-mismatch-report-finds-102432398.html>
