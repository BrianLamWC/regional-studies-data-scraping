"""Slide chart: what drove the change in employment 2015-2025 in Japan, Korea and China.

Splits each country's change in employment into a population effect and an employment-rate effect, by 5-year age
band, then sums the bands into all ages (part 1, waterfalls) and into 15-29 / 30-59 / 60+ (part 2, net change).
  population effect      = (population 2025 - population 2015) x employment rate 2015
  employment-rate effect = (rate 2025 - rate 2015) x population 2025
The two add up to the net change exactly. (The design rules ask for this base-year split, not a midpoint split.)

Data, all from data/processed/:
  - Japan: Labour Force Survey employment and employment rates by 5-year age; population = employment / rate.
  - Korea: EAPS via the OECD, the same way.
  - China: ILO modelled estimates (Nov. 2026). The ILO gives China's participation rate for 15-24, 25-54, 55-64 and
    65+, and its unemployment rate for 15-24 and 25+; with UN WPP 2024 population these give employment by band,
    which adds up to the ILO's own employment total. China's own census (2010 and 2020 long form) supplies the age
    profile of employment rates inside each ILO band, which splits off 25-29 and 60-64: the 2015 profile is the
    mean of the two censuses, the 2025 profile is the 2020 census.
Draws three PNGs: both parts on one slide (4c), and each part as its own slide (4c1, 4c2). Slide 4c2 shows
each age group's change as a % of the country's 2015 employment, so the three countries share one scale.
4c1 and 4c2 have no title, subtitle or source, so they can fill the slide under its own title; the script
prints that text instead. The separate slides'
titles are claims about the numbers, and check_titles() fails if the data stops supporting them.
Run with --table to print the numbers and checks without drawing.
"""
import math
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from common import BACKGROUND, CHARTS, CHINA, JAPAN, KOREA, MISMATCH, NEW_JOBS, PROCESSED

YEARS = [2015, 2025]
BANDS = ["15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49", "50-54", "55-59", "60-64",
         "65-69", "70-74", "75+"]
GROUPS = {"15–29": BANDS[:3], "30–59": BANDS[3:9], "60+": BANDS[9:]}
ILO_BANDS = {"15-24": BANDS[:2], "25-54": BANDS[2:8], "55-64": BANDS[8:10], "65+": BANDS[10:]}
WPP_75PLUS = ["75-79", "80-84", "85-89", "90-94", "95-99", "100+"]
COUNTRIES = {JAPAN: "Japan", KOREA: "Korea", CHINA: "China"}
STEPS = {"population": "Population effect", "rate": "Employment-rate effect", "net": "Net change"}
METHOD = "Population effect valued at 2015 employment rates; employment-rate effect at 2025 population."
SOURCE = ("Source: Japan Labour Force Survey (e-Stat), Korea EAPS (OECD), China ILO modelled estimates (Nov 2026) "
          "and census 2010/2020, UN WPP 2024; own calculations.")
NAME = f"{NEW_JOBS}/4c_job_change_population_vs_rate"  # both parts on one slide, plus the numbers as .csv
# The same two parts as separate charts, drawn without title, subtitle or source so the chart can fill the space
# under the slide's own title: main() prints that text for the slides. check_titles() fails if the numbers stop
# supporting the titles.
CHART_SIZE = (13.333, 6.0)  # slide width; the height leaves room for the slide's title above
NET_ROW = 3.35  # 4c2: y position of the all-ages bar, set apart from the three age groups
EFFECTS_NAME = f"{NEW_JOBS}/4c1_job_change_effects_all_ages"
EFFECTS_TITLE = "Changing employment rates, not population,\ndrove job change in all three countries"
EFFECTS_SUBTITLE = f"Change in employment, all ages, 2015–2025.\n{METHOD}"
AGES_NAME = f"{NEW_JOBS}/4c2_job_change_by_age_group"
AGES_SUBTITLE = ("Net change in employment by age group and for all ages, 2015–2025, as a % of each country's 2015 "
                 "employment; millions in brackets.")
TITLE = "Older workers drove job growth in Japan and Korea;\nin China, demographics alone cut jobs"
SUBTITLE = f"Change in employment, 2015–2025. {METHOD}"
SMALL = {"value": 15, "tick": 14, "country": 18}  # font sizes, two parts on one slide
LARGE = {"value": 17, "tick": 15, "country": 20}  # one part per slide

# Palette (reference palette in make_charts.py): two effect colours plus net in dark grey; younger ages in part 2
# take a light tint of the same grey.
SURFACE, INK, INK2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
POPULATION, RATE, NET, YOUNGER = "#2a78d6", "#eb6834", "#2b2a28", "#c6c5bf"
OLDER = "#1baf7a"  # 60+ on slide 4c2: categorical slot 3, so it can't be read as slide 4c1's dark net bars
COLOURS = {"population": POPULATION, "rate": RATE, "net": NET}


def read(name: str, years=YEARS) -> pd.DataFrame:
    df = pd.read_csv(PROCESSED / f"{name}.csv")
    df = df[df.period.astype(str).isin([str(y) for y in years])]
    return df.assign(period=df.period.astype(int))


def wide(df: pd.DataFrame, ages: list[str], years=YEARS, **match) -> pd.DataFrame:
    """Rows = ages, columns = years, for sex Total and the given column values."""
    df = df[df.sex == "Total"]
    for column, value in match.items():
        df = df[df[column] == value]
    out = df.pivot_table(index="age", columns="period", values="value")
    missing = set(ages) - set(out.index)
    if missing:
        raise RuntimeError(f"missing ages {sorted(missing)}")
    return out.loc[ages, years]


def survey(employment: str, rates: str, country: str, to_millions: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Employment and population (millions) by band from a labour force survey: population = employment / rate."""
    e = read(employment).query("country == @country and level == 0 and indicator == 'Employed persons'")
    emp = wide(e, BANDS) * to_millions
    rate = wide(read(rates).query("country == @country and indicator == 'Employment rate'"), BANDS) / 100
    total = wide(e, ["15+"]).loc["15+"] * to_millions
    if (emp.sum() - total).abs().max() > 0.02:  # bands are rounded separately from the published total
        raise RuntimeError(f"{country}: bands sum to {emp.sum().round(2).to_dict()}, total {total.round(2).to_dict()}")
    return emp, emp / rate


def china() -> tuple[pd.DataFrame, pd.DataFrame]:
    """ILO employment by its four age bands, split into 5-year bands with the census age profile."""
    rates = read(f"{NEW_JOBS}/ilo_employment_rates").query("country == @CHINA")
    lfpr = wide(rates.query("indicator == 'Labour force participation rate'"), list(ILO_BANDS)) / 100
    unemployment = wide(read(f"{MISMATCH}/ilo_unemployment_rate").query("country == @CHINA"), ["15-24", "25+"]) / 100
    ilo = read(f"{NEW_JOBS}/ilo_employment").query("country == @CHINA and indicator == 'Employed persons' and level == 0")
    ilo_total = wide(ilo, ["15+"]).loc["15+"] / 1000
    wpp = read(f"{BACKGROUND}/un_wpp_population").query("country == @CHINA and indicator == 'Population'")
    wpp = wide(wpp, BANDS[:-1] + WPP_75PLUS) / 1000
    pop = pd.concat([wpp.loc[BANDS[:-1]], wpp.loc[WPP_75PLUS].sum().to_frame("75+").T])
    census = read(f"{NEW_JOBS}/nbs_china_census_employment_rates", [2010, 2020]).query("indicator == 'Employment rate'")
    census = wide(census.replace({"age": {"16-19": "15-19"}}), BANDS, [2010, 2020])
    profile = pd.DataFrame({2015: census.mean(axis=1), 2025: census[2020]})

    emp = pd.DataFrame(index=BANDS, columns=YEARS, dtype=float)
    for band, fine in ILO_BANDS.items():
        u = unemployment.loc["15-24" if band == "15-24" else "25+"]
        band_emp = lfpr.loc[band] * (1 - u) * pop.loc[fine].sum()
        scale = band_emp / (profile.loc[fine] * pop.loc[fine]).sum()
        emp.loc[fine] = profile.loc[fine] * scale * pop.loc[fine]
    if (emp.sum() - ilo_total).abs().max() > 0.05:
        raise RuntimeError(f"China: bands sum to {emp.sum().round(2).to_dict()}, ILO total {ilo_total.round(2).to_dict()}")
    return emp, pop


def decompose(emp: pd.DataFrame, pop: pd.DataFrame) -> pd.DataFrame:
    rate = emp / pop
    return pd.DataFrame({"population": (pop[2025] - pop[2015]) * rate[2015],
                         "rate": (rate[2025] - rate[2015]) * pop[2025],
                         "net": emp[2025] - emp[2015]})


def results() -> dict[str, pd.DataFrame]:
    inputs = {JAPAN: survey(f"{NEW_JOBS}/estat_lfs_employment", f"{NEW_JOBS}/estat_lfs_employment_rates", JAPAN, 0.01),
              KOREA: survey(f"{NEW_JOBS}/oecd_korea_lfs_employment", f"{NEW_JOBS}/oecd_korea_lfs_employment_rates",
                            KOREA, 0.001),
              CHINA: china()}
    out = {}
    for country, (emp, pop) in inputs.items():
        bands = decompose(emp, pop)
        groups = pd.DataFrame({g: bands.loc[b].sum() for g, b in GROUPS.items()}).T
        groups.loc["All ages"] = bands.sum()
        groups["net_pct"] = groups["net"] / emp[2015].sum() * 100  # % of the country's 2015 employment
        out[country] = groups
    return out


def check(out: dict[str, pd.DataFrame]) -> list[str]:
    """Population + rate must equal net exactly; also report labels whose rounded values don't add up."""
    notes = []
    for country, d in out.items():
        gap = (d.population + d.rate - d.net).abs().max()
        if gap > 1e-9:
            raise RuntimeError(f"{country}: population + rate effect differs from net by {gap}")
        for row, r in d.iterrows():
            if round(round(r.population, 1) + round(r.rate, 1), 1) != round(r.net, 1):
                notes.append(f"{COUNTRIES[country]} {row}: rounded labels {r.population:+.1f} and {r.rate:+.1f} "
                             f"don't add up to {r.net:+.1f}")
    return notes


def label(value: float) -> str:
    text = f"{abs(value):.1f} m"
    return text if text == "0.0 m" else ("+" if value > 0 else "−") + text


def place(ax, end: float, start: float, y: float, text: str, pad: float, **style) -> None:
    """Label just beyond the far end of a bar running from start to end."""
    right = end >= start
    ax.text(max(end, start) + pad if right else min(end, start) - pad, y, text, va="center",
            ha="left" if right else "right", color=INK, **style)


def check_titles(out: dict[str, pd.DataFrame]) -> None:
    """The separate slides' titles are claims about the numbers: fail if the data stops supporting them."""
    for country, d in out.items():
        if abs(d.loc["All ages", "rate"]) <= abs(d.loc["All ages", "population"]):
            raise RuntimeError(f"{COUNTRIES[country]}: population effect is not smaller, rewrite the 4c1 title")
        if d.loc[list(GROUPS), "net"].idxmax() != "60+":
            raise RuntimeError(f"{COUNTRIES[country]}: 60+ is not the largest gain, rewrite the 4c2 title")
    if out[CHINA].loc["15–29", "net"] >= 0:
        raise RuntimeError("China: employment of 15-29s did not fall, rewrite the 4c2 title")


def ages_title(out: dict[str, pd.DataFrame]) -> str:
    """China's fall for 15-29s is the biggest number on slide 4c2, so the title names it."""
    fall = abs(out[CHINA].loc["15–29", "net"])
    nearly = "nearly " if fall < round(fall) else ""
    return ("Workers aged 60+ gained the most jobs everywhere;\n"
            f"in China, employment of under-30s fell by {nearly}{round(fall)} m")


def pct(value: float) -> str:
    text = f"{abs(value):.1f}%"
    return text if text == "0.0%" else ("+" if value > 0 else "−") + text


def grid_ticks(lo: float, hi: float, step: int) -> list[int]:
    """Ticks every step from just below the lowest value to just above the highest, and no further: the space
    beyond holds labels, not data."""
    return list(range(math.floor(lo / step) * step, math.ceil(hi / step) * step + 1, step))


def axis(ax, locator, unit: str = "") -> None:
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(lambda v, _: (f"{v:+.0f}".replace("-", "−") + unit) if v else "0")


def slide(title: str, subtitle: str) -> plt.Figure:
    fig = plt.figure(figsize=(13.333, 7.5))  # a 16:9 slide, so point sizes match the slide's
    fig.text(0.035, 0.965, title, fontsize=25, fontweight="bold", va="top", linespacing=1.15)
    fig.text(0.035, 0.939 - 0.0533 * (title.count("\n") + 1), subtitle, fontsize=12.5, color=INK2, va="top",
             linespacing=1.4)
    fig.text(0.035, 0.022, SOURCE, fontsize=11, color=MUTED, va="bottom")
    return fig


def effects_scale(out: dict[str, pd.DataFrame]) -> tuple[tuple[float, float], list[int]]:
    """One x scale for all three waterfalls, with room for the labels, and its ticks every 10 m."""
    ends = [v for d in out.values()
            for v in (0, d.loc["All ages", "population"], d.loc["All ages"][["population", "rate"]].sum())]
    span = max(ends) - min(ends)
    return (min(ends) - 0.30 * span, max(ends) + 0.22 * span), grid_ticks(min(ends), max(ends), 10)


def waterfall(ax, d: pd.DataFrame, scale: tuple[tuple[float, float], list[int]], size: dict) -> None:
    """All ages: population effect -> employment-rate effect -> net change."""
    xlim, ticks = scale
    p, r = d.loc["All ages", "population"], d.loc["All ages", "rate"]
    bars = {"population": (0, p), "rate": (p, p + r), "net": (0, p + r)}
    pad = 0.012 * (xlim[1] - xlim[0])
    for y, (step, (start, end)) in enumerate(bars.items()):
        ax.barh(y, end - start, left=start, height=0.62, color=COLOURS[step])
        place(ax, end, start, y, label(end - start), pad, fontsize=size["value"],
              fontweight="bold" if step == "net" else "normal")
    ax.plot([p, p], [0.31, 0.69], color=INK2, lw=1.3, ls=(0, (3, 2)))
    ax.plot([p + r, p + r], [1.31, 1.69], color=INK2, lw=1.3, ls=(0, (3, 2)))
    ax.set_yticks(range(3), list(STEPS.values()), fontsize=size["tick"], color=INK2)
    ax.set_xlim(xlim)
    ax.set_ylim(2.55, -0.55)
    axis(ax, matplotlib.ticker.FixedLocator(ticks))


def age_bars(ax, d: pd.DataFrame, size: dict, bar=0.62) -> None:
    """Net change by age group, 60+ picked out. Each panel has its own scale: China's 15-29 bar would flatten
    Japan and Korea on a shared one."""
    nets = list(d.loc[list(GROUPS), "net"]) + [0]
    span = max(nets) - min(nets)
    xlim = (min(nets) - 0.55 * span if min(nets) < 0 else -0.08 * span,
            max(nets) + 0.55 * span if max(nets) > 0 else 0.08 * span)
    pad = 0.015 * (xlim[1] - xlim[0])
    for y, group in enumerate(GROUPS):
        v = d.loc[group, "net"]
        ax.barh(y, v, height=bar, color=NET if group == "60+" else YOUNGER)
        place(ax, v, 0, y, label(v), pad, fontsize=size["value"], fontweight="bold" if group == "60+" else "normal")
    ax.set_yticks(range(3), list(GROUPS), fontsize=size["tick"], color=INK2)
    ax.set_xlim(xlim)
    ax.set_ylim(2.55, -0.55)
    axis(ax, matplotlib.ticker.MaxNLocator(5, integer=True))


def age_shares(ax, d: pd.DataFrame, scale: tuple[tuple[float, float], list[int]]) -> None:
    """Net change by age group as a % of the country's 2015 employment, on one scale for all three countries,
    labelled with the % and the change in millions. Below the age groups, set a little apart, the all-ages net
    change: their sum, in the dark grey and bold label of slide 4c1's net bars."""
    xlim, ticks = scale
    pad = 0.008 * (xlim[1] - xlim[0])
    rows = {group: (y, OLDER if group == "60+" else YOUNGER) for y, group in enumerate(GROUPS)}
    rows["All ages"] = (NET_ROW, NET)
    for row, (y, colour) in rows.items():
        share, net = d.loc[row, "net_pct"], d.loc[row, "net"]
        ax.barh(y, share, height=0.62, color=colour)
        place(ax, share, 0, y, f"{pct(share)} ({label(net)})", pad, fontsize=LARGE["value"],
              fontweight="bold" if row == "All ages" else "normal")
    ax.set_yticks([y for y, _ in rows.values()], [*GROUPS, STEPS["net"]], fontsize=LARGE["tick"], color=INK2)
    ax.set_xlim(xlim)
    ax.set_ylim(NET_ROW + 0.55, -0.55)
    axis(ax, matplotlib.ticker.FixedLocator(ticks), "%")


def style(ax) -> None:
    ax.axvline(0, color=AXIS, lw=1.2, zorder=0)
    ax.grid(axis="x", color=GRID, lw=0.7)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0, pad=8)
    ax.tick_params(axis="x", length=0, labelsize=12, colors=MUTED, pad=3)
    for spine in ax.spines.values():
        spine.set_visible(False)


def save(fig: plt.Figure, name: str) -> None:
    """Fail if any title, label or value runs off the slide or into another one, then write the PNG."""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    texts = fig.texts + [t for ax in fig.axes for t in ax.texts + ax.get_yticklabels() + [ax.xaxis.label]]
    texts = [t for t in texts if t.get_visible() and t.get_text()]
    boxes = [t.get_window_extent(renderer) for t in texts]
    for text, box in zip(texts, boxes):
        if box.x0 < 0 or box.x1 > fig.bbox.width or box.y0 < 0 or box.y1 > fig.bbox.height:
            raise RuntimeError(f"{name}: text runs off the image: {text.get_text()[:60]!r}")
    for i, (a, box_a) in enumerate(zip(texts, boxes)):
        for b, box_b in zip(texts[i + 1:], boxes[i + 1:]):
            if box_a.overlaps(box_b):
                raise RuntimeError(f"{name}: {a.get_text()[:40]!r} overlaps {b.get_text()[:40]!r}")
    path = CHARTS / f"{name}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"wrote {path.relative_to(CHARTS.parent)}")


def draw_combined(out: dict[str, pd.DataFrame]) -> None:
    fig = slide(TITLE, SUBTITLE)
    top, bottom, gap = 0.675, 0.125, 0.045
    height = (top - bottom - 2 * gap) / 3
    columns = {"All ages: population and employment-rate effects": (0.035, 0.62),
               "Net change by age group": (0.63, 0.965)}
    for header, (x0, x1) in columns.items():
        fig.text(x0, top + 0.075, header, fontsize=16, fontweight="bold", color=INK2, va="bottom")
        fig.add_artist(plt.Line2D([x0, x1], [top + 0.066] * 2, transform=fig.transFigure, color=AXIS, lw=1))
    fig.text(0.965, top + 0.075, "scale differs by country", fontsize=12, color=MUTED, va="bottom", ha="right")
    scale = effects_scale(out)
    for i, (country, d) in enumerate(out.items()):
        y0 = top - (i + 1) * height - i * gap
        fig.text(0.035, y0 + height + 0.006, COUNTRIES[country], fontsize=SMALL["country"], fontweight="bold",
                 va="bottom")
        ax = fig.add_axes([0.215, y0, 0.405, height])
        ax2 = fig.add_axes([0.70, y0, 0.265, height])
        waterfall(ax, d, scale, SMALL)
        age_bars(ax2, d, SMALL)
        for a in (ax, ax2):
            style(a)
        ax.tick_params(axis="x", labelbottom=(i == 2))
        if i == 2:
            for a in (ax, ax2):
                a.set_xlabel("Millions of jobs", fontsize=12, color=MUTED, labelpad=4)
    save(fig, NAME)


def draw_effects(out: dict[str, pd.DataFrame]) -> None:
    """Separate chart 1: the all-ages waterfalls, stacked on one x scale."""
    fig = plt.figure(figsize=CHART_SIZE)
    top, bottom, gap = 0.925, 0.085, 0.065
    height = (top - bottom - 2 * gap) / 3
    scale = effects_scale(out)
    for i, (country, d) in enumerate(out.items()):
        y0 = top - (i + 1) * height - i * gap
        fig.text(0.015, y0 + height + 0.008, COUNTRIES[country], fontsize=LARGE["country"], fontweight="bold",
                 va="bottom")
        ax = fig.add_axes([0.215, y0, 0.77, height])
        waterfall(ax, d, scale, LARGE)
        style(ax)
        ax.tick_params(axis="x", labelbottom=(i == 2))
        if country == KOREA:  # the shared scale leaves Japan's and Korea's bars short: say why
            ax.text(-0.05 * (scale[0][1] - scale[0][0]), 1, "One scale for all three countries:\n"
                    "Japan and Korea are small next to China", ha="right", va="center", fontsize=13, color=MUTED,
                    linespacing=1.35, bbox={"facecolor": SURFACE, "edgecolor": "none", "pad": 3})
        if i == 2:
            ax.set_xlabel("Millions of jobs", fontsize=12, color=MUTED, labelpad=4)
    save(fig, EFFECTS_NAME)


def draw_ages(out: dict[str, pd.DataFrame]) -> None:
    """Separate chart 2: net change by age group and for all ages as a % of 2015 employment, stacked on one x
    scale."""
    fig = plt.figure(figsize=CHART_SIZE)
    top, bottom, gap = 0.925, 0.085, 0.065
    height = (top - bottom - 2 * gap) / 3
    shares = [v for d in out.values() for v in d["net_pct"]] + [0]
    span = max(shares) - min(shares)
    scale = (min(shares) - 0.34 * span, max(shares) + 0.34 * span), grid_ticks(min(shares), max(shares), 5)
    for i, (country, d) in enumerate(out.items()):
        y0 = top - (i + 1) * height - i * gap
        fig.text(0.015, y0 + height + 0.008, COUNTRIES[country], fontsize=LARGE["country"], fontweight="bold",
                 va="bottom")
        ax = fig.add_axes([0.11, y0, 0.875, height])
        age_shares(ax, d, scale)
        style(ax)
        ax.tick_params(axis="x", labelbottom=(i == 2))
        if i == 2:
            ax.set_xlabel("% of the country's 2015 employment", fontsize=12, color=MUTED, labelpad=4)
    save(fig, AGES_NAME)


def draw(out: dict[str, pd.DataFrame]) -> None:
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica Neue", "Arial", "DejaVu Sans"],
                         "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE})
    draw_combined(out)
    draw_effects(out)
    draw_ages(out)


def main() -> None:
    out = results()
    notes = check(out)
    check_titles(out)
    table = pd.concat({COUNTRIES[c]: d for c, d in out.items()}).round(3)
    print(table.to_string())
    print("population + rate = net for every country and age group")
    for note in notes:
        print("NOTE:", note)
    path = CHARTS / f"{NAME}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    table.rename_axis(["country", "age"]).to_csv(path)
    if "--table" not in sys.argv:
        draw(out)
    for name, title, subtitle in [(EFFECTS_NAME, EFFECTS_TITLE, EFFECTS_SUBTITLE),
                                  (AGES_NAME, ages_title(out), AGES_SUBTITLE)]:
        print(f"\nSlide text for {name.split('/')[-1]}.png (not drawn on the chart):")
        print(f"  Title:    {title.replace(chr(10), ' ')}\n  Subtitle: {subtitle.replace(chr(10), ' ')}\n  {SOURCE}")


if __name__ == "__main__":
    main()
