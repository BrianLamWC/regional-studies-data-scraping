"""Japan charts. Reads the Japan rows of data/processed/<analysis>/, writes charts/<analysis>/*.png (folders in common.py).

Charts are named after the Group 2 (Jobs) analysis they serve, in suggested slide order: 4a1-4a2 #4 who got the
new jobs, 4b #4b who isn't working, 5a-5e #5 the mismatch map. background/ holds the charts made earlier to choose
the focus sectors and period.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

from common import BACKGROUND, CHARTS, JAPAN, MISMATCH, NEW_JOBS, PROCESSED

# Reference palette from the dataviz guidelines (light mode).
SURFACE, INK, INK2, MUTED = "#fcfcfb", "#0b0b0b", "#52514e", "#898781"
GRID, AXIS, CONTEXT = "#e1e0d9", "#c3c2b7", "#c3c2b7"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]  # categorical slots 1-4, fixed order
CARE = "#e87ba4"  # categorical slot 5; validated beside slots 1-3, needs direct labels (CVD 6.1 vs aqua)
HIGHLIGHT = SERIES[0]

# Proposed focus sectors (see data-sources.md). The Tankan has no health & social work series.
FOCUS_ESRI = ["建設業", "運輸・郵便業", "宿泊・飲食サービス業", "保健衛生・社会事業", "製造業"]
FOCUS_TANKAN = {  # sector -> short English label, in fixed colour order
    "非製造業/建設": "Construction",
    "非製造業/運輸・郵便": "Transport & postal",
    "非製造業/宿泊・飲食サービス": "Accommodation & food",
    "製造業": "Manufacturing",
}
BASE_YEAR, LAST_YEAR = 1995, 2024

# Group 2 (Jobs): analysis #4 compares 2015 with 2025.
LFS_BASE, LFS_LAST = 2015, 2025
# Processed files by analysis folder (see common.py).
UN_WPP, ESRI = f"{BACKGROUND}/un_wpp_population", f"{BACKGROUND}/esri_by_industry"
TANKAN, HELLOWORK = f"{MISMATCH}/boj_tankan_employment_di", f"{MISMATCH}/estat_hellowork_by_occupation"
LFS_FILES = [f"{NEW_JOBS}/estat_lfs_employment", f"{NEW_JOBS}/estat_lfs_employment_rates",
             f"{MISMATCH}/estat_lfs_unemployment_rate"]
LFS_SOURCE = "Source: MIC Labour Force Survey via the e-Stat API, {} (data/processed/{})"
DIVERGING = LinearSegmentedColormap.from_list("red_gray_blue", ["#e34948", "#f0efec", "#2a78d6"])  # loss / none / gain
TIME_RAMP = LinearSegmentedColormap.from_list("blue_250_600", ["#86b6ef", "#184f95"])  # earlier -> later
LFS_SECTION_EN = {  # Labour Force Survey section -> short English label
    "農業，林業": "Agriculture & forestry", "漁業": "Fisheries", "鉱業，採石業，砂利採取業": "Mining & quarrying",
    "建設業": "Construction", "製造業": "Manufacturing", "電気・ガス・熱供給・水道業": "Utilities",
    "情報通信業": "Information & communications", "運輸業，郵便業": "Transport & postal",
    "卸売業，小売業": "Wholesale & retail", "金融業，保険業": "Finance & insurance",
    "不動産業，物品賃貸業": "Real estate & rental", "学術研究，専門・技術サービス業": "Professional & technical services",
    "宿泊業，飲食サービス業": "Accommodation & food", "生活関連サービス業，娯楽業": "Personal services & leisure",
    "教育，学習支援業": "Education", "医療，福祉": "Health care & welfare", "複合サービス事業": "Post offices & co-ops",
    "サービス業（他に分類されないもの）": "Other services", "公務（他に分類されるものを除く）": "Government",
    "分類不能の産業": "Unclassified",
}
LFS_FOCUS = {"建設業", "運輸業，郵便業", "宿泊業，飲食サービス業", "医療，福祉", "製造業"}
FIVE_YEAR = ["15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49", "50-54", "55-59", "60-64"]

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.family": "sans-serif", "font.sans-serif": ["Helvetica Neue", "Arial", "DejaVu Sans"], "font.size": 10,
    "text.color": INK, "axes.labelcolor": INK2, "xtick.color": MUTED, "ytick.color": INK2,
    "axes.edgecolor": AXIS, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "lines.linewidth": 2,
})


def read(name: str, **kwargs) -> pd.DataFrame:
    """Japan rows of a processed file (the shared files also hold Korea and China)."""
    df = pd.read_csv(PROCESSED / f"{name}.csv", **kwargs)
    return df[df.country == JAPAN]


def short(label: str) -> str:
    """'Health & social work (Q)' -> 'Health & social work'."""
    return label.rsplit(" (", 1)[0] if label.endswith(")") else label


def finish(fig, title: str, subtitle: str, source: str, name: str) -> None:
    fig.text(0.02, 0.97, title, fontsize=13.5, fontweight="bold", va="top")
    fig.text(0.02, 0.915, subtitle, fontsize=9.5, color=INK2, va="top", linespacing=1.4)
    fig.text(0.02, 0.02, source, fontsize=8, color=MUTED, va="bottom")
    path = CHARTS / f"{name}.png"  # name includes the analysis folder
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200)
    plt.close(fig)
    print(f"wrote {path.relative_to(CHARTS.parent)}")


def spread(values: dict, gap: float) -> dict:
    """Nudge end-label positions apart so they do not overlap."""
    placed, last = {}, None
    for key, value in sorted(values.items(), key=lambda kv: kv[1]):
        y = value if last is None or value - last >= gap else last + gap
        placed[key], last = y, y
    return placed


def working_age_population() -> None:
    un = read(UN_WPP, dtype={"age": str})
    s = un[(un.indicator == "Population") & (un.age == "15-64") & (un.sex == "Total")].set_index("period").value / 1000
    s = s.loc[1950:2070]
    est, proj = s.loc[:2023], s.loc[2023:]
    peak_year, peak = int(s.idxmax()), s.max()

    fig = plt.figure(figsize=(10, 5.6))
    ax = fig.add_axes([0.07, 0.12, 0.88, 0.66])
    ax.plot(est.index, est.values, color=HIGHLIGHT)
    ax.plot(proj.index, proj.values, color=HIGHLIGHT, linestyle=(0, (4, 3)))
    for year, value, text, offset in [
        (peak_year, peak, f"{peak_year} peak\n{peak:.1f}m", (0, 12)),
        (2025, s[2025], f"2025\n{s[2025]:.1f}m", (14, 6)),
        (2070, s[2070], f"2070\n{s[2070]:.1f}m", (-6, 12)),
    ]:
        ax.scatter([year], [value], s=36, color=HIGHLIGHT, edgecolor=SURFACE, linewidth=2, zorder=3)
        ax.annotate(text, (year, value), xytext=offset, textcoords="offset points", ha="center",
                    fontsize=9, color=INK2)
    ax.set_ylim(0, 100)
    ax.set_xlim(1950, 2072)
    ax.set_ylabel("Millions")
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    decline = (s[2025] / peak - 1) * 100
    finish(fig,
           f"Japan's working-age population peaked in {peak_year} and has fallen {abs(decline):.0f}% since",
           f"Population aged 15–64. Solid line: UN estimates to 2023. Dashed: UN medium-variant projection, "
           f"{s[2070]:.0f}m by 2070.",
           "Source: UN World Population Prospects 2024 (data/processed/background/un_wpp_population.csv)",
           f"{BACKGROUND}/working_age_population")


def tankan_by_industry() -> None:
    t = read(TANKAN)
    quarter = t.period.max()
    latest = t[t.period == quarter]
    keep = latest[(latest.sector.isin(["全産業", "製造業", "金融機関"]))
                  | ((latest.level == 2) & latest.sector.str.startswith("非製造業/"))]
    keep = keep.assign(label=[FOCUS_TANKAN.get(s, en.split("/")[-1]) for s, en in zip(keep.sector, keep.sector_en)])
    keep = keep.sort_values("value", ascending=False)  # most negative ends up on top

    fig = plt.figure(figsize=(10, 6.4))
    ax = fig.add_axes([0.33, 0.15, 0.62, 0.65])
    colors = [MUTED if s == "全産業" else HIGHLIGHT if s in FOCUS_TANKAN else CONTEXT for s in keep.sector]
    ax.barh(keep.label, keep.value, color=colors, height=0.62)
    for y, v in enumerate(keep.value):
        ax.text(v - 1, y, f"{v:.0f}", va="center", ha="right", fontsize=8.5, color=INK2)
    for tick, sector in zip(ax.get_yticklabels(), keep.sector):
        tick.set_fontweight("bold" if sector in FOCUS_TANKAN else "normal")
    ax.axvline(0, color=AXIS, linewidth=1)
    ax.set_xlim(keep.value.min() - 10, 5)
    ax.set_xlabel("DI (% points); further left = more firms short of staff")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    top = keep.sort_values("value").label.head(3).tolist()
    finish(fig,
           f"Staff shortages are worst in {top[0].lower()}, {top[1].lower()} and {top[2].lower()}",
           f"Bank of Japan Tankan employment conditions DI, {quarter}, all firm sizes: % of firms with excess staff minus % short of staff.\n"
           "Blue, bold: proposed focus sectors. Dark gray: all industries. Health & social work is not covered by the Tankan.",
           "Source: Bank of Japan, Tankan, via the BOJ time-series API (data/processed/5_mismatch/boj_tankan_employment_di.csv)",
           f"{MISMATCH}/5c_tankan_shortage_by_industry")


def tankan_trend() -> None:
    t = read(TANKAN)
    t = t.assign(x=t.period.str[:4].astype(int) + (t.period.str[-1].astype(int) - 1) / 4)
    t = t[t.x >= BASE_YEAR]

    fig = plt.figure(figsize=(10, 5.8))
    ax = fig.add_axes([0.07, 0.11, 0.74, 0.67])
    allind = t[t.sector == "全産業"]
    ax.plot(allind.x, allind.value, color=MUTED, linewidth=1.5)
    ends = {"All industries": allind.value.iloc[-1]}
    for color, (sector, label) in zip(SERIES, FOCUS_TANKAN.items()):
        s = t[t.sector == sector]
        ax.plot(s.x, s.value, color=color, label=label)
        ends[label] = s.value.iloc[-1]
    x_end = t.x.max()
    for label, y in spread(ends, gap=5).items():
        color = MUTED if label == "All industries" else SERIES[list(FOCUS_TANKAN.values()).index(label)]
        ax.plot([x_end + 0.2, x_end + 0.9], [ends[label], y], color=color, linewidth=0.8)
        ax.text(x_end + 1.1, y, f"{label} {ends[label]:.0f}", va="center", fontsize=9, color=INK2)
    ax.axhline(0, color=AXIS, linewidth=1)
    ax.set_xlim(BASE_YEAR, x_end + 0.2)
    ax.set_ylabel("DI (% points)")
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="lower left", frameon=False, fontsize=9, ncol=4)
    finish(fig,
           "Since 2013, shortages have deepened most in construction, transport and accommodation & food",
           "Bank of Japan Tankan employment conditions DI, all firm sizes, quarterly. Below zero = more firms short of staff "
           "than with excess staff.\nGray: all industries. Accommodation & food is surveyed from 2004; its 2020–21 spike is "
           "the COVID-19 collapse in demand.",
           "Source: Bank of Japan, Tankan, via the BOJ time-series API (data/processed/5_mismatch/boj_tankan_employment_di.csv)",
           f"{MISMATCH}/5d_tankan_shortage_trend")


def esri_wide(indicator_prefix: str) -> pd.DataFrame:
    e = read(ESRI)
    d = e[e.indicator.str.startswith(indicator_prefix) & (e.level == 1)]
    return d.pivot(index="sector", columns="period", values="value"), d.drop_duplicates("sector").set_index("sector").sector_en


def ranked_bars(values: pd.Series, names: pd.Series, fmt: str, xlabel: str, title: str, subtitle: str, name: str,
                reference: tuple[str, float] | None = None) -> None:
    order = values.copy()
    if reference:
        order["__ref__"] = reference[1]
    order = order.sort_values()
    labels = [reference[0] if s == "__ref__" else short(names[s]) for s in order.index]
    colors = [MUTED if s == "__ref__" else HIGHLIGHT if s in FOCUS_ESRI else CONTEXT for s in order.index]
    fig = plt.figure(figsize=(10, 6.6))
    ax = fig.add_axes([0.33, 0.15, 0.6, 0.65])
    ax.barh(labels, order.values, color=colors, height=0.62)
    span = order.max() - min(order.min(), 0)
    for y, v in enumerate(order.values):
        ax.text(v + (span * 0.01 if v >= 0 else -span * 0.01), y, fmt.format(v), va="center",
                ha="left" if v >= 0 else "right", fontsize=8.5, color=INK2)
    for tick, sector in zip(ax.get_yticklabels(), order.index):
        tick.set_fontweight("bold" if sector in FOCUS_ESRI else "normal")
    ax.axvline(0, color=AXIS, linewidth=1)
    ax.set_xlim(min(order.min(), 0) - span * 0.12, order.max() + span * 0.12)
    ax.set_xlabel(xlabel)
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    finish(fig, title, subtitle,
           "Source: Cabinet Office ESRI national accounts, 2024 annual estimates, 2020 base (data/processed/background/esri_by_industry.csv)",
           name)


def employment_change() -> None:
    emp, names = esri_wide("Persons employed")
    e = read(ESRI)
    total = e[(e.indicator == "Persons employed") & (e.sector == "合計")].set_index("period").value
    change = (emp[LAST_YEAR] / emp[BASE_YEAR] - 1) * 100
    top = change.idxmax()
    ranked_bars(change, names, "{:+.0f}%", f"Change in persons employed, {BASE_YEAR}–{LAST_YEAR} (%)",
                f"Health & social work employment rose {change[top]:.0f}% since {BASE_YEAR}; construction and manufacturing shrank",
                f"Persons employed by industry, calendar years {BASE_YEAR} and {LAST_YEAR}. "
                f"Health & social work: {emp.loc[top, BASE_YEAR] / 100:.1f}m in {BASE_YEAR}, {emp.loc[top, LAST_YEAR] / 100:.1f}m in {LAST_YEAR}.\n"
                "Blue, bold: proposed focus sectors. Dark gray: all industries.",
                f"{BACKGROUND}/employment_change_by_industry",
                reference=("All industries", (total[LAST_YEAR] / total[BASE_YEAR] - 1) * 100))


def productivity_growth() -> None:
    va, names = esri_wide("Real value added")
    persons, _ = esri_wide("Persons employed")
    hours, _ = esri_wide("Hours worked")
    if not 1000 < hours[LAST_YEAR].median() < 2600:
        raise RuntimeError("Hours worked no longer looks like annual hours per person; check the ESRI table")
    per_hour = va / (persons * hours)
    years = LAST_YEAR - BASE_YEAR
    growth = ((per_hour[LAST_YEAR] / per_hour[BASE_YEAR]) ** (1 / years) - 1) * 100
    ranked_bars(growth, names, "{:+.1f}%", f"Average annual growth in real value added per hour worked, {BASE_YEAR}–{LAST_YEAR} (%)",
                "Output per hour fell in accommodation & food and in health & social work; manufacturing rose",
                f"Real value added (chain-linked, 2020 prices) ÷ (persons employed × annual hours per person), by industry, "
                f"{BASE_YEAR}–{LAST_YEAR}.\nBlue, bold: proposed focus sectors. Shortage sectors with flat or falling "
                "productivity cannot easily make up for fewer workers.",
                f"{BACKGROUND}/productivity_growth_by_industry")


def hellowork_ratios() -> None:
    h = read(HELLOWORK)
    # From 2013, when the occupations below start; 2001-2012 use the 1999 classification.
    r = h[(h.indicator == "Active openings-to-applicants ratio") & ~h.source.str.contains("1999")].sort_values("period")
    lines = [  # colours follow the matching sectors in chart 5d
        ("建設・採掘従事者", "Construction & mining", SERIES[0]),
        ("輸送・機械運転従事者/自動車運転従事者", "Motor vehicle drivers", SERIES[1]),
        ("サービス職業従事者/接客・給仕職業従事者", "Waiting & serving staff", SERIES[2]),
        ("介護関係職種", "Care-related occupations", CARE),
    ]
    every = r[r.sector == "職業計"].set_index("period").value
    first, last = int(every.index.min()), int(every.index.max())

    fig = plt.figure(figsize=(10, 5.8))
    ax = fig.add_axes([0.07, 0.11, 0.7, 0.67])
    ax.plot(every.index, every.values, color=MUTED, linewidth=1.5)
    ends, colors = {"All occupations": every.iloc[-1]}, {"All occupations": MUTED}
    for sector, label, color in lines:
        s = r[r.sector == sector].set_index("period").value
        ax.plot(s.index, s.values, color=color, label=label)
        ends[label], colors[label] = s.iloc[-1], color
    for label, y in spread(ends, gap=0.3).items():
        ax.plot([last + 0.1, last + 0.45], [ends[label], y], color=colors[label], linewidth=0.8)
        ax.text(last + 0.55, y, f"{label} {ends[label]:.2f}", va="center", fontsize=9, color=INK2)
    ax.axvline(2022.5, color=AXIS, linewidth=1)
    ax.text(2022.6, 5.9, "Occupation\nclassification\nchanged", fontsize=8, color=MUTED, va="top")
    ax.set_ylim(0, 6)
    ax.set_xlim(first, last + 0.1)
    ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    ax.set_ylabel("Job openings per applicant")
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper left", frameon=False, fontsize=9, ncol=2)
    care, average = ends["Care-related occupations"], ends["All occupations"]
    finish(fig,
           f"Care work has {care:.1f} job openings per applicant, {care / average:.1f} times the all-occupation average",
           f"Hello Work active openings-to-applicants ratio by occupation, annual average, regular jobs incl. part-time, "
           f"{first}–{last}.\nCare and construction stayed high through COVID-19; driving and serving jobs dipped in "
           "2020–21. Gray: all occupations.",
           "Source: MHLW Employment Referrals (Hello Work listings only) via the e-Stat file catalogue "
           "(data/processed/5_mismatch/estat_hellowork_by_occupation.csv)",
           f"{MISMATCH}/5b_openings_per_applicant_trend")


def lfs() -> pd.DataFrame:
    return pd.concat([read(name, dtype={"age": str}) for name in LFS_FILES], ignore_index=True)


def employment_change_by_band(e: pd.DataFrame, bands: dict, by: str) -> pd.DataFrame:
    """Change in employed persons LFS_BASE -> LFS_LAST in thousands, rows = `by` values, columns = age bands.
    Bands are sums of published 5-year groups; a cell missing in one year ("-", none) counts as 0."""
    wide = e[e.period.isin([LFS_BASE, LFS_LAST])].pivot_table(index=[by, "age"], columns="period", values="value",
                                                              aggfunc="sum", fill_value=0)
    change = (wide[LFS_LAST] - wide[LFS_BASE]) * 10  # 10,000s -> thousands
    out = {band: change[change.index.get_level_values("age").isin(ages)].groupby(level=by).sum()
           for band, ages in bands.items()}
    return pd.DataFrame(out).fillna(0)


def job_change_by_age() -> None:
    df = lfs()
    e = df[(df.indicator == "Employed persons") & (df.level == 0) & (df.sex != "Total")]
    bands = {"15–24": FIVE_YEAR[0:2], "25–34": FIVE_YEAR[2:4], "35–44": FIVE_YEAR[4:6], "45–54": FIVE_YEAR[6:8],
             "55–64": FIVE_YEAR[8:10], "65–69": ["65-69"], "70+": ["70+"]}
    change = employment_change_by_band(e, bands, "sex")
    total = df[(df.indicator == "Employed persons") & (df.level == 0) & (df.age == "15+")].set_index(["sex", "period"]).value
    growth = {sex: (total[(sex, LFS_LAST)] - total[(sex, LFS_BASE)]) * 10 for sex in ["Total", "Male", "Female"]}

    fig = plt.figure(figsize=(10, 5.8))
    ax = fig.add_axes([0.09, 0.12, 0.88, 0.64])
    x, width = np.arange(len(bands)), 0.38
    for offset, sex, label, color in [(-1, "Male", "Men", SERIES[0]), (1, "Female", "Women", SERIES[1])]:
        values = change.loc[sex]
        ax.bar(x + offset * (width / 2 + 0.01), values, width, color=color, label=label)
        for xi, v in zip(x + offset * (width / 2 + 0.01), values):
            ax.text(xi, v + (12 if v >= 0 else -12), f"{v:+,.0f}", ha="center", va="bottom" if v >= 0 else "top",
                    fontsize=8, color=INK2)
    ax.axhline(0, color=AXIS, linewidth=1)
    ax.set_xticks(x, list(bands))
    ax.set_xlabel("Age group")
    ax.set_ylabel("Change in people employed (thousands)")
    ax.set_ylim(change.values.min() - 60, change.values.max() + 60)
    ax.grid(axis="x", visible=False)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    finish(fig,
           f"Employment rose by {growth['Total'] / 1000:.1f}m from {LFS_BASE} to {LFS_LAST}, and women took "
           f"{growth['Female'] / growth['Total']:.0%} of the new jobs",
           f"Change in people employed by age group, {LFS_BASE} to {LFS_LAST}, annual averages. Much of the age pattern "
           "follows generation size: the 1971–74 baby-boom cohort moved\nfrom its 40s into its 50s and the 1947–49 cohort "
           "passed 70, on top of rising employment rates. Groups are sums of 5-year groups rounded to 10,000s.",
           LFS_SOURCE.format("table 0003007108", "4_new_jobs/estat_lfs_employment.csv"),
           f"{NEW_JOBS}/4a1_job_change_by_age")


def job_change_by_sector_age() -> None:
    df = lfs()
    e = df[(df.indicator == "Employed persons") & (df.level == 1) & (df.sex == "Total")]
    # Most industries publish only 65+ (no 65-69 / 70+ split), so use it directly.
    bands = {"15–34": FIVE_YEAR[0:4], "35–44": FIVE_YEAR[4:6], "45–54": FIVE_YEAR[6:8], "55–64": FIVE_YEAR[8:10],
             "65+": ["65+"]}
    grid = employment_change_by_band(e, bands, "sector")
    totals = employment_change_by_band(e.assign(age=e.age.replace({"15+": "all"})), {"all": ["all"]}, "sector")["all"]
    order = totals.sort_values().index  # largest gain ends up on top
    grid, totals = grid.loc[order], totals.loc[order]
    limit = np.abs(grid.values).max()

    fig = plt.figure(figsize=(10, 8.4))
    ax = fig.add_axes([0.3, 0.09, 0.52, 0.74])
    ax.pcolormesh(grid.values, cmap=DIVERGING, norm=TwoSlopeNorm(0, -limit, limit), edgecolors=SURFACE, linewidth=2)
    for (row, col), v in np.ndenumerate(grid.values):
        ax.text(col + 0.5, row + 0.5, f"{v:+,.0f}" if round(v) else "0", ha="center", va="center", fontsize=8.5,
                color=INK)
    for row, v in enumerate(totals.values):
        ax.text(len(bands) + 0.15, row + 0.5, f"{v:+,.0f}", ha="left", va="center", fontsize=8.5, color=INK,
                fontweight="bold")
    ax.text(len(bands) + 0.15, len(order) + 0.25, "All ages", ha="left", va="bottom", fontsize=9, color=INK2)
    ax.set_xticks(np.arange(len(bands)) + 0.5, list(bands))
    ax.xaxis.tick_top()
    ax.set_yticks(np.arange(len(order)) + 0.5, [LFS_SECTION_EN.get(s, s) for s in order])
    for tick, sector in zip(ax.get_yticklabels(), order):
        tick.set_fontweight("bold" if sector in LFS_FOCUS else "normal")
    ax.tick_params(length=0)
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_visible(False)
    top = order[-1]
    old = grid.loc[top, ["55–64", "65+"]].sum()
    finish(fig,
           f"{LFS_SECTION_EN[top]} added the most jobs ({totals[top]:+,.0f}k); over-55s filled "
           f"{old / totals[top]:.0%} of them",
           f"Change in people employed by industry and age group, {LFS_BASE} to {LFS_LAST}, thousands. Blue = more "
           "workers, red = fewer. Bold: proposed focus sectors.\nCells are sums of 5-year age groups rounded to "
           "10,000s, so they may not add exactly to the all-ages total.",
           LFS_SOURCE.format("table 0003007108", "4_new_jobs/estat_lfs_employment.csv"),
           f"{NEW_JOBS}/4a2_job_change_by_sector_age")


def employment_rate_by_age_sex() -> None:
    df = lfs()
    ages = FIVE_YEAR + ["65-69", "70-74", "75-79", "80-84", "85+"]
    r = df[(df.indicator == "Employment rate") & df.age.isin(ages) & df.period.isin([LFS_BASE, LFS_LAST])]
    rate = r.pivot_table(index="age", columns=["sex", "period"], values="value").loc[ages]
    gap = rate[("Male", LFS_LAST)] - rate[("Female", LFS_LAST)]
    widest = gap.idxmax()
    # Not working = employed / employment rate - employed, from the employment table's matching age groups.
    emp = df[(df.indicator == "Employed persons") & (df.level == 0) & (df.period == LFS_LAST)].set_index(["sex", "age"]).value
    def not_working(sex, groups):
        return sum(emp[(sex, a)] * (100 / rate.loc[a, (sex, LFS_LAST)] - 1) for a in groups) * 10  # thousands
    women_pool = not_working("Female", FIVE_YEAR[2:])
    older_pool = not_working("Total", ["65-69"])

    fig = plt.figure(figsize=(10, 5.8))
    ax = fig.add_axes([0.08, 0.13, 0.88, 0.63])
    x = np.arange(len(ages))
    for sex, label, color in [("Male", "Men", SERIES[0]), ("Female", "Women", SERIES[1])]:
        ax.plot(x, rate[(sex, LFS_BASE)], color=color, linewidth=1.5, linestyle=(0, (3, 2)), alpha=0.55,
                label=f"{label}, {LFS_BASE}")
        ax.plot(x, rate[(sex, LFS_LAST)], color=color, label=f"{label}, {LFS_LAST}")
    i = ages.index(widest)
    ax.annotate("", xy=(i, rate.loc[widest, ("Female", LFS_LAST)]), xytext=(i, rate.loc[widest, ("Male", LFS_LAST)]),
                arrowprops=dict(arrowstyle="<->", color=INK2, linewidth=1, shrinkA=3, shrinkB=3))
    ax.text(i + 0.15, (rate.loc[widest, ("Female", LFS_LAST)] + rate.loc[widest, ("Male", LFS_LAST)]) / 2,
            f"{gap[widest]:.0f}-point gap", fontsize=9, color=INK2, va="center",
            bbox=dict(facecolor=SURFACE, edgecolor="none", pad=1.5))
    ax.set_xticks(x, [a.replace("-", "–") for a in ages])
    ax.set_xlabel("Age group")
    ax.set_ylabel("Employment rate (% of the age group)")
    ax.set_ylim(0, 100)
    ax.grid(axis="x", visible=False)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper right", frameon=False, fontsize=9, ncol=2)
    everywhere = (rate[("Female", LFS_LAST)] > rate[("Female", LFS_BASE)]).all()
    finish(fig,
           f"Women's employment rates rose {'at every age' if everywhere else 'at most ages'} since {LFS_BASE}, "
           f"but the gap with men is still {gap[widest]:.0f} points at {widest.replace('-', '–')}",
           f"Share of each age group in work, annual averages. Solid: {LFS_LAST}. Dashed: {LFS_BASE}. The untapped pool "
           f"in {LFS_LAST}: {women_pool / 1000:.1f}m women aged 25–64 and\n{older_pool / 1000:.1f}m people aged "
           "65–69 were not in work (unemployed or outside the labour force).",
           LFS_SOURCE.format("tables 0002060049 and 0003007108", "4_new_jobs/"),
           f"{NEW_JOBS}/4b_employment_rate_by_age_sex")


def unemployment_vs_openings() -> None:
    df = lfs()
    u = df[(df.indicator == "Unemployment rate") & (df.sex == "Total") & (df.age == "15+")].set_index("period").value
    h = read(HELLOWORK)
    o = h[h.sector == "一般職業紹介計"].set_index("period").value
    d = pd.DataFrame({"u": u, "o": o}).dropna().loc[1990:]
    first, last = int(d.index.min()), int(d.index.max())
    # The 1990s year with the same unemployment rate as the latest year shows how far the curve has shifted.
    same = d.loc[:1999][(d.loc[:1999].u - d.u[last]).abs() < 0.05]
    then = int(same.index[0]) if len(same) else None

    fig = plt.figure(figsize=(10, 6.2))
    ax = fig.add_axes([0.08, 0.14, 0.86, 0.64])
    points = d[["u", "o"]].to_numpy()
    segments = np.stack([points[:-1], points[1:]], axis=1)
    shade = np.linspace(0, 1, len(segments))
    ax.add_collection(LineCollection(segments, colors=TIME_RAMP(shade), linewidth=2))
    ax.scatter(d.u, d.o, s=30, c=TIME_RAMP(np.linspace(0, 1, len(d))), edgecolor=SURFACE, linewidth=1.5, zorder=3)
    labels = {1990: (-10, 4, "right"), 1999: (0, -14, "center"), 2002: (8, 0, "left"), 2006: (8, 4, "left"),
              2009: (0, -14, "center"), 2015: (8, 2, "left"), 2019: (0, 9, "center"), 2020: (8, -4, "left"),
              last: (-9, -6, "right")}
    if then:
        labels[then] = (-9, 0, "right")
        ax.annotate("", xy=(d.u[last], d.o[last] - 0.03), xytext=(d.u[then], d.o[then] + 0.03),
                    arrowprops=dict(arrowstyle="->", color=MUTED, linewidth=1, linestyle=(0, (3, 2))))
    for year, (dx, dy, ha) in labels.items():
        ax.annotate(str(year), (d.u[year], d.o[year]), xytext=(dx, dy), textcoords="offset points", ha=ha,
                    va="center", fontsize=9, color=INK2)
    ax.set_xlim(1.5, 6)
    ax.set_ylim(0.3, 1.8)
    ax.set_xlabel("Unemployment rate (%)")
    ax.set_ylabel("Job openings per applicant")
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    if then:
        title = (f"Same unemployment, more openings: at {d.u[last]:.1f}%, {d.o[then]:.2f} openings per applicant "
                 f"in {then}, {d.o[last]:.2f} in {last}")
    else:
        title = "Job openings rise when unemployment falls"
    finish(fig, title,
           f"Japan, annual averages, {first}–{last}; the line darkens with time. Year to year, openings rise when "
           "unemployment falls (the business cycle).\nAn outward shift (more openings at the same unemployment rate) "
           "is what a growing mismatch looks like, but a shrinking pool of\njobseekers has the same effect. Openings: "
           "Hello Work headline ratio (all general jobs, public job centres only).",
           "Sources: MIC Labour Force Survey via e-Stat, table 0002060049; MHLW Employment Referrals, long-run table 3 "
           "(data/processed/5_mismatch/)",
           f"{MISMATCH}/5e_unemployment_vs_openings")


def mismatch_openings_vs_applicants() -> None:
    h = read(HELLOWORK)
    year = int(h[h.indicator == "Active job applicants"].period.max())
    y = h[(h.period == year) & (h.level == 1) & (h.sector != "分類不能の職業")]
    d = y.pivot_table(index="sector_en", columns="indicator", values="value")
    d = d[["Active job openings", "Active job applicants"]].rename(columns=lambda c: c.split()[-1]) / 1000
    d["ratio"] = d.openings / d.applicants

    fig = plt.figure(figsize=(10, 6.6))
    ax = fig.add_axes([0.09, 0.11, 0.86, 0.68])
    ax.set_xscale("log")
    ax.set_yscale("log")
    line = np.array([3, 1000])
    ax.plot(line, line, color=AXIS, linewidth=1)
    ax.set_xlim(3, 1000)
    ax.set_ylim(3, 1000)
    (x0, y0), (x1, y1) = ax.transData.transform([(10, 10), (100, 100)])
    ax.text(35, 38, "1 opening per applicant", rotation=np.degrees(np.arctan2(y1 - y0, x1 - x0)),
            rotation_mode="anchor", fontsize=8.5, color=MUTED, ha="center", va="bottom")
    ax.text(5, 600, "More openings than applicants:\nshort of workers", fontsize=9, color=MUTED, va="top")
    ax.text(700, 5, "More applicants than openings:\ncrowded", fontsize=9, color=MUTED, ha="right", va="bottom")
    colors = [CARE if s == "Care-related occupations" else HIGHLIGHT for s in d.index]
    ax.scatter(d.applicants, d.openings, s=46, color=colors, edgecolor=SURFACE, linewidth=2, zorder=3)
    offsets = {"Clerical": (8, 4, "left"), "Care-related occupations": (-8, 0, "right"),
               "Service": (-8, 0, "right"), "Professional & technical": (8, -2, "left"), "Sales": (-8, 0, "right"),
               "Production process": (6, 12, "left"), "Carrying, cleaning & packaging": (6, -12, "left"),
               "Transport & machine operation": (8, 0, "left"), "Construction & mining": (-8, 6, "right"),
               "Security": (8, 0, "left"), "Agriculture, forestry & fishing": (8, -4, "left"),
               "Managers": (8, 0, "left")}
    for name, row in d.iterrows():
        dx, dy, ha = offsets.get(name, (8, 0, "left"))
        ax.annotate(f"{name} {row.ratio:.2f}", (row.applicants, row.openings), xytext=(dx, dy),
                    textcoords="offset points", ha=ha, va="center", fontsize=8.5, color=INK2)
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_xlabel("Active job applicants (thousands, log scale)")
    ax.set_ylabel("Active job openings (thousands, log scale)")
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    clerical, care = d.loc["Clerical"], d.loc["Care-related occupations"]
    finish(fig,
           f"Clerical work has {1 / clerical.ratio:.1f} applicants per opening; care work has {care.ratio:.1f} "
           "openings per applicant",
           f"Hello Work active job openings and applicants by occupation, {year} annual average, regular jobs incl. "
           "part-time. Labels give openings per applicant.\nCare-related occupations (pink) cut across the major groups. "
           "Public job centres only: private job sites are not counted.",
           "Source: MHLW Employment Referrals via the e-Stat file catalogue (data/processed/5_mismatch/estat_hellowork_by_occupation.csv)",
           f"{MISMATCH}/5a_openings_vs_applicants")


def main() -> None:
    working_age_population()
    tankan_by_industry()
    tankan_trend()
    employment_change()
    productivity_growth()
    hellowork_ratios()
    job_change_by_age()
    job_change_by_sector_age()
    employment_rate_by_age_sex()
    unemployment_vs_openings()
    mismatch_openings_vs_applicants()


if __name__ == "__main__":
    main()
