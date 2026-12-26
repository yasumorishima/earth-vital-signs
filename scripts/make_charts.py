"""Draw the README charts from data/.

Usage: python scripts/make_charts.py <out_dir>

Writes today.png (the latest value of each indicator in plain words), spiral.gif (monthly
global temperature since 1940 as a spiral), tower.gif (the same temperatures by week as a
turning 3D tower, one ring per year), globe.gif (the ocean's difference from normal on a
turning Earth, see globe.py; the only chart that downloads something), race.gif (this year against the warmest year,
year-to-date), sea_ice_year.gif (this year's sea ice drawn week by week) and
air_temperature.png, sea_ice.png, sst.png, co2.png. The workflow pushes them to the `charts` branch, which the
README links to, so they follow the data without adding images to the history of main.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import cm  # noqa: E402
from matplotlib.animation import FuncAnimation, PillowWriter  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402
from matplotlib.patheffects import withStroke  # noqa: E402
from PIL import Image  # noqa: E402

import web_pages  # noqa: E402
from globe import globe_gif  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"
GREY, RED, BLACK, BLUE = "#c4c4c4", "#d62728", "#222222", "#1f77b4"
MONTHS = ([1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335],
          ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
SOURCE = "github.com/yasumorishima/earth-vital-signs"

plt.rcParams.update({
    "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
    "axes.titlesize": 15, "axes.titleweight": "bold", "axes.labelsize": 12,
    "xtick.labelsize": 11, "ytick.labelsize": 11, "legend.fontsize": 11,
    "axes.spines.top": False, "axes.spines.right": False,
})


def by_year(df: pd.DataFrame) -> pd.DataFrame:
    return df.assign(year=df.date.dt.year, doy=df.date.dt.dayofyear)


def full_years(df: pd.DataFrame, current: int) -> pd.Series:
    """Years with (nearly) every day, excluding the current one."""
    n = df[df.year < current].groupby("year").size()
    return n[n >= 300].index


def footer(fig, text: str) -> None:
    fig.text(0.99, 0.01, f"{text} · {SOURCE}", ha="right", va="bottom", fontsize=9, color="#777777")


def spaghetti(ax, df: pd.DataFrame, col: str, current: int, highlight: int | None, label: str | None) -> None:
    """One grey line per complete year, the highlighted year in black, the current year in red."""
    years = full_years(df, current)
    for y, g in df[df.year.isin(years)].groupby("year"):
        if y != highlight:
            ax.plot(g.doy, g[col], color=GREY, lw=0.6, alpha=0.7)
    if highlight is not None:
        h = df[df.year == highlight]
        ax.plot(h.doy, h[col], color=BLACK, lw=1.8, label=label)
    t = df[df.year == current]
    ax.plot(t.doy, t[col], color=RED, lw=2.6, label=f"{current}")
    last = t.iloc[-1]
    ax.plot(last.doy, last[col], "o", color=RED, ms=6)
    ax.set_xlim(1, 366)
    ax.set_xticks(*MONTHS)
    ax.legend(loc="best", frameon=False)


def air_chart(out: Path) -> None:
    air = by_year(pd.read_csv(DATA / "air_temperature_daily.csv", parse_dates=["date"]))
    cur = int(air.year.max())
    years = full_years(air, cur)
    means = air[air.year.isin(years)].groupby("year").global_2t_anom_preindustrial.mean()
    rec = int(means.idxmax())
    fig, ax = plt.subplots(figsize=(11, 5.6))
    spaghetti(ax, air, "global_2t_anom_preindustrial", cur, rec, f"{rec} (warmest year, {means.max():.2f} C)")
    ax.axhline(1.5, color=BLUE, ls="--", lw=1.1)
    ax.text(4, 1.53, "1.5 C", color=BLUE, fontsize=11)
    last = air.iloc[-1]
    ax.set_ylabel("Above 1850-1900 (C)")
    ax.set_title(f"Global air temperature, every day since {int(years.min())} "
                 f"(latest {last.date:%d %b %Y}: {last.global_2t_anom_preindustrial:+.2f} C)")
    footer(fig, "ERA5 via Copernicus Climate Pulse")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "air_temperature.png", dpi=100)
    plt.close(fig)


def sea_ice_chart(out: Path) -> None:
    ice = by_year(pd.read_csv(DATA / "sea_ice_extent_daily.csv", parse_dates=["date"]))
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2))
    for ax, hemi, name in zip(axes, ("north", "south"), ("Arctic", "Antarctic")):
        h = ice[ice.hemisphere == hemi].dropna(subset=["extent_mkm2"])
        cur = int(h.year.max())
        years = full_years(h, cur)
        mins = h[h.year.isin(years)].groupby("year").extent_mkm2.min()
        low = int(mins.idxmin())
        spaghetti(ax, h, "extent_mkm2", cur, low, f"{low} (lowest minimum)")
        last = h.iloc[-1]
        ax.set_title(f"{name} sea ice extent (latest {last.date:%d %b}: {last.extent_mkm2:.2f} million km²)")
        ax.set_ylabel("Million km²")
    footer(fig, "NSIDC Sea Ice Index")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "sea_ice.png", dpi=100)
    plt.close(fig)


def sst_chart(out: Path) -> None:
    sst = by_year(pd.read_csv(DATA / "sst_daily.csv", parse_dates=["date"], low_memory=False))
    cur = int(sst.year.max())
    years = full_years(sst, cur)
    means = sst[sst.year.isin(years)].groupby("year").world_60s_60n.mean()
    rec = int(means.idxmax())
    fig, ax = plt.subplots(figsize=(11, 5.6))
    spaghetti(ax, sst, "world_60s_60n", cur, rec, f"{rec} (warmest year)")
    last = sst.iloc[-1]
    ax.set_ylabel("Sea surface temperature, 60S-60N (C)")
    ax.set_title(f"Ocean surface temperature since {int(years.min())} "
                 f"(latest {last.date:%d %b %Y}: {last.world_60s_60n:.2f} C)")
    footer(fig, "NOAA OISST v2.1")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "sst.png", dpi=100)
    plt.close(fig)


def co2_chart(out: Path) -> None:
    co2 = pd.read_csv(DATA / "co2_daily_mauna_loa.csv", parse_dates=["date"]).dropna(subset=["co2_ppm"])
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(co2.date, co2.co2_ppm, color=BLACK, lw=0.5, alpha=0.8)
    last = co2.iloc[-1]
    ax.plot(last.date, last.co2_ppm, "o", color=RED, ms=7)
    ax.set_ylabel("CO2 at Mauna Loa (ppm)")
    ax.set_title(f"Daily CO2 at Mauna Loa since {co2.date.min():%Y} "
                 f"(latest {last.date:%d %b %Y}: {last.co2_ppm:.1f} ppm)")
    footer(fig, "NOAA GML / Scripps")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "co2.png", dpi=100)
    plt.close(fig)


def race_gif(out: Path) -> None:
    """The notebook's race: this year's year-to-date mean against the warmest year's."""
    air = by_year(pd.read_csv(DATA / "air_temperature_daily.csv", parse_dates=["date"]))
    latest = air.date.max()
    # in January a few days say little, so the race stays on the year before for its first month
    y = latest.year if (air.year == latest.year).sum() >= 30 else latest.year - 1
    done = air[air.year.isin(full_years(air, y))].groupby("year").global_2t_anom_preindustrial.mean()
    rec, rec_mean = int(done.idxmax()), float(done.max())
    r = air[air.year == rec].set_index("doy").global_ytd_anom_preindustrial
    t = air[air.year == y].set_index("doy").global_ytd_anom_preindustrial
    end = int(t.index.max())
    steps = list(range(7, end + 1, 7)) + ([end] if end % 7 else [])
    lo, hi = min(r.min(), t.min()) - 0.1, max(r.max(), t.max()) + 0.1

    fig, ax = plt.subplots(figsize=(8, 4.6))
    fig.subplots_adjust(left=0.11, right=0.97, top=0.88, bottom=0.12)  # fixed frame: nothing moves
    ax.set_xlim(1, 366)
    ax.set_ylim(lo, hi)
    ax.set_xticks([1, 91, 182, 274], ["Jan", "Apr", "Jul", "Oct"])
    ax.set_ylabel("Year-to-date mean above 1850-1900 (C)", fontsize=10)
    ax.set_title(f"Will {y} beat {rec}, the warmest year ({rec_mean:.2f} C)?", fontsize=14)
    ax.axhline(rec_mean, color=BLACK, ls=":", lw=1)
    (lr,) = ax.plot([], [], color=BLACK, lw=2, label=f"{rec}")
    (lt,) = ax.plot([], [], color=RED, lw=2.8, label=f"{y}")
    ax.legend(loc="lower right", frameon=False)
    stamp = ax.text(0.03, 0.9, "", transform=ax.transAxes, fontsize=16, fontweight="bold")
    gap = ax.text(0.03, 0.8, "", transform=ax.transAxes, fontsize=12)
    fig.text(0.99, 0.01, f"ERA5 via Copernicus Climate Pulse · {SOURCE}", ha="right", fontsize=8, color="#777777")

    def frame(d):
        lr.set_data(r.index[r.index <= d], r[r.index <= d])
        lt.set_data(t.index[t.index <= d], t[t.index <= d])
        stamp.set_text((pd.Timestamp(y, 1, 1) + pd.Timedelta(days=d - 1)).strftime("%d %b %Y"))
        diff = t.get(d, np.nan) - r.get(d, np.nan)
        gap.set_text(f"{y} minus {rec}: {diff:+.2f} C")
        gap.set_color(RED if diff > 0 else BLACK)
        return lr, lt, stamp, gap

    # hold the last frame for about two seconds before the loop restarts
    FuncAnimation(fig, frame, frames=steps + [steps[-1]] * 12, blit=False).save(
        out / "race.gif", writer=PillowWriter(fps=6), dpi=80)
    plt.close(fig)


def years_on_record(df: pd.DataFrame, col: str, day: pd.Timestamp) -> int:
    """How many years have a value on this calendar day, up to and including its year (the `of` of a rank)."""
    d = df.dropna(subset=[col])
    same = (d.date.dt.month == day.month) & (d.date.dt.day == day.day) & (d.date.dt.year <= day.year)
    return int(same.sum())


def nth(n: int) -> str:
    """1st, 2nd, 3rd, 4th, 11th, 12th, 13th, 21st, 22nd ..."""
    return f"{n}" + ("th" if n % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))


def ordinal(n: int) -> str:
    return "highest" if n == 1 else f"{nth(n)} highest"


def lowest(n: int) -> str:
    return "lowest" if n == 1 else f"{nth(n)} lowest"


def ice_year(ice: pd.DataFrame) -> int:
    """The year the sea ice animation shows: in January a few days say little, so it stays on the
    year before until both hemispheres have 30 values (as race_gif does)."""
    y = int(ice.date.dt.year.max())
    have = ice[ice.date.dt.year == y].dropna(subset=["extent_mkm2"]).groupby("hemisphere").size()
    return y if min(have.get("north", 0), have.get("south", 0)) >= 30 else y - 1


def today_card(out: Path) -> None:
    """The latest value of each indicator, in plain words, ranked against the same calendar day."""
    air = pd.read_csv(DATA / "air_temperature_daily.csv", parse_dates=["date"])
    sst = pd.read_csv(DATA / "sst_daily.csv", parse_dates=["date"], low_memory=False)
    ice = pd.read_csv(DATA / "sea_ice_extent_daily.csv", parse_dates=["date"])
    co2 = pd.read_csv(DATA / "co2_daily_mauna_loa.csv", parse_dates=["date"]).dropna(subset=["co2_ppm"])
    enso = pd.read_csv(DATA / "enso_monthly.csv", parse_dates=["date"]).dropna(subset=["oni_anom"])

    tiles = []  # (heading, big number, what it means, rank line, alarming?)
    a = air.dropna(subset=["global_2t_anom_preindustrial"]).iloc[-1]
    n = years_on_record(air, "global_2t_anom_preindustrial", a.date)
    r = int(a.global_rank_warmest_for_day)
    tiles.append(("AIR TEMPERATURE", f"{a.global_2t_anom_preindustrial:+.2f} °C",
                  "warmer than before industry (1850-1900)",
                  f"{ordinal(r)} for {a.date:%-d %b} in {n} years"
                  + (" (preliminary)" if a.status != "final" else ""), r <= 3))
    o = sst.dropna(subset=["world_60s_60n_anom_1991_2020"]).iloc[-1]
    n = years_on_record(sst, "world_60s_60n", o.date)
    r = int(o.world_60s_60n_rank_warmest_for_day)
    tiles.append(("OCEAN SURFACE", f"{o.world_60s_60n_anom_1991_2020:+.2f} °C",
                  "above the 1991-2020 normal (60°S-60°N)",
                  f"{ordinal(r)} for {o.date:%-d %b} in {n} years", r <= 3))
    for hemi, name in (("north", "ARCTIC SEA ICE"), ("south", "ANTARCTIC SEA ICE")):
        h = ice[ice.hemisphere == hemi].dropna(subset=["extent_mkm2", "rank_lowest_for_day"])
        i = h.iloc[-1]
        n = years_on_record(h, "extent_mkm2", i.date)  # all years, as the rank counts them
        r = int(i.rank_lowest_for_day)
        tiles.append((name, f"{i.extent_mkm2:.1f} million km²",
                      f"{abs(i.extent_anom_1991_2020_mkm2):.1f} million km² "
                      f"{'less' if i.extent_anom_1991_2020_mkm2 < 0 else 'more'} than the 1991-2020 normal",
                      f"{lowest(r)} for {i.date:%-d %b} in {n} years", r <= 3))
    c = co2.iloc[-1]
    recent = co2[co2.date > c.date - pd.Timedelta(days=30)].co2_ppm.mean()
    year_ago = co2[(co2.date > c.date - pd.Timedelta(days=395)) & (co2.date <= c.date - pd.Timedelta(days=365))].co2_ppm.mean()
    tiles.append(("CO₂ IN THE AIR", f"{c.co2_ppm:.0f} ppm",
                  "about 280 ppm before industry (Hawaii)",
                  f"{recent - year_ago:+.1f} ppm on a year ago (30-day means)", True))
    e = enso.iloc[-1]
    v = e.oni_anom
    kind = "El Niño" if v >= 0.5 else "La Niña" if v <= -0.5 else "Neutral"
    size = ("very strong " if abs(v) >= 2 else "strong " if abs(v) >= 1.5 else
            "moderate " if abs(v) >= 1 else "weak ") if kind != "Neutral" else ""
    months = {"DJF": "Dec-Feb", "JFM": "Jan-Mar", "FMA": "Feb-Apr", "MAM": "Mar-May", "AMJ": "Apr-Jun",
              "MJJ": "May-Jul", "JJA": "Jun-Aug", "JAS": "Jul-Sep", "ASO": "Aug-Oct", "SON": "Sep-Nov",
              "OND": "Oct-Dec", "NDJ": "Nov-Jan"}
    tiles.append(("EL NIÑO / LA NIÑA", (size + kind)[0].upper() + (size + kind)[1:],
                  "Pacific swing that shifts world weather",
                  f"ONI {v:+.2f} °C ({months.get(e.season, e.season)} {e.date:%Y})", abs(v) >= 1.5))

    fig = plt.figure(figsize=(12, 6.6))
    fig.text(0.03, 0.93, "Earth's vital signs today", fontsize=24, fontweight="bold", color=BLACK)
    fig.text(0.03, 0.885, "Each number is compared with the same calendar day in every earlier year "
             "(ranks: 1 = record).", fontsize=11.5, color="#555555")
    w, hgt, gx, gy = 0.3, 0.37, 0.0167, 0.035
    for k, (head, big, means, rank, alarm) in enumerate(tiles):
        col, row = k % 3, k // 3
        x0 = 0.03 + col * (w + gx)
        y0 = 0.45 - row * (hgt + gy)
        fig.patches.append(FancyBboxPatch((x0, y0), w, hgt, boxstyle="round,pad=0,rounding_size=0.015",
                                          transform=fig.transFigure, facecolor="#fbeaea" if alarm else "#f2f2f2",
                                          edgecolor="none"))
        accent = RED if alarm else "#555555"
        fig.text(x0 + 0.02, y0 + hgt - 0.06, head, fontsize=12, fontweight="bold", color=accent)
        fig.text(x0 + 0.02, y0 + hgt - 0.165, big, fontsize=27 if len(big) < 14 else 21,
                 fontweight="bold", color=BLACK)
        fig.text(x0 + 0.02, y0 + 0.115, means, fontsize=10.5, color="#444444", wrap=True)
        fig.text(x0 + 0.02, y0 + 0.045, rank, fontsize=11, fontweight="bold", color=accent)
    fig.text(0.97, 0.015, f"NOAA, NSIDC, Copernicus · {SOURCE}", ha="right", fontsize=9, color="#777777")
    fig.savefig(out / "today.png", dpi=100)
    plt.close(fig)


def spiral_gif(out: Path) -> None:
    """Monthly global temperature above 1850-1900 wound around a clock of months, one turn per year."""
    air = pd.read_csv(DATA / "air_temperature_daily.csv", parse_dates=["date"])
    d = air.set_index("date").global_2t_anom_preindustrial
    g = d.groupby(d.index.to_period("M"))
    mon = g.mean().where(g.count() >= 0.9 * g.mean().index.days_in_month).dropna()  # months with 90% of days
    offset = 1.0  # radius = anomaly + offset, so cold months stay inside the 0 C circle
    theta = 2 * np.pi * (mon.index.month - 1) / 12
    rad = mon.values + offset
    years = sorted(set(mon.index.year))

    fig = plt.figure(figsize=(5.6, 6.0))
    ax = fig.add_axes([0.1, 0.08, 0.8, 0.78], projection="polar")
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    ax.set_xticks(2 * np.pi * np.arange(12) / 12, MONTHS[1])
    ax.set_yticks([])
    ax.set_ylim(0, max(rad.max(), 2.0 + offset) + 0.15)
    ax.spines["polar"].set_visible(False)
    circle = np.linspace(0, 2 * np.pi, 200)
    for level, c in [(0.0, "#888888"), (1.5, "#ff7f0e"), (2.0, RED)]:
        ax.plot(circle, np.full_like(circle, level + offset), color=c, lw=1.4, ls="--" if level else "-", zorder=5)
        ax.text(np.deg2rad(8), level + offset, f"{level:+.1f} °C", color=c, fontsize=10, ha="left", zorder=6,
                fontweight="bold", bbox=dict(facecolor="white", edgecolor="none", pad=1, alpha=0.85))
    colors = cm.viridis(np.linspace(0, 1, len(years)))
    lines = {}
    for k, y in enumerate(years):
        m = (mon.index.year == y) | ((mon.index.year == y - 1) & (mon.index.month == 12))  # join to last December
        (lines[y],) = ax.plot(theta[m], rad[m], color=colors[k], lw=1.4)
        lines[y].set_visible(False)
    fig.text(0.5, 0.95, "Global temperature above 1850-1900, month by month", ha="center", fontsize=13)
    stamp = fig.text(0.5, 0.45, "", ha="center", va="center", fontsize=22, fontweight="bold", color="#333333")
    fig.text(0.99, 0.01, f"ERA5 via Copernicus · {SOURCE}", ha="right", fontsize=7, color="#777777")

    def frame(i):
        for y in years[: i + 1]:
            lines[y].set_visible(True)
        stamp.set_text(str(years[i]))
        return []

    FuncAnimation(fig, frame, frames=list(range(len(years))) + [len(years) - 1] * 12, blit=False).save(
        out / "spiral.gif", writer=PillowWriter(fps=8), dpi=64)
    plt.close(fig)


def tower_gif(out: Path) -> None:
    """Weekly global temperature above 1850-1900 as a turning tower: one ring per year, newest on top,
    wider where warmer. The surface is painted back to front, so it needs no 3D library."""
    air = pd.read_csv(DATA / "air_temperature_daily.csv", parse_dates=["date"]).dropna(
        subset=["global_2t_anom_preindustrial"])
    week = ((air.date.dt.dayofyear - 1) // 7).clip(upper=51)
    g = air.groupby([air.date.dt.year, week]).global_2t_anom_preindustrial
    grid = g.mean().where(g.size() >= 3).unstack()  # year x week; a week needs 3 days
    years, v = grid.index.to_numpy(), grid.to_numpy()
    n = len(years)
    v = np.column_stack([v, np.append(v[1:, 0], np.nan)])  # close each ring onto next year's first week
    height = 2.7

    def place(value, year_index, w):
        """Radius grows with the value, height with time, the angle is the time of year."""
        rad, a = 0.40 + 0.44 * np.asarray(value), 2 * np.pi * np.asarray(w) / 52
        z = ((np.asarray(year_index) + np.asarray(w) / 52) / n - 0.5) * height
        return np.stack(np.broadcast_arrays(rad * np.sin(a), rad * np.cos(a), z), axis=-1)

    p = place(v, np.arange(n)[:, None], np.arange(53)[None, :])
    quads = np.stack([p[:-1, :-1], p[:-1, 1:], p[1:, 1:], p[1:, :-1]], axis=2).reshape(-1, 4, 3)
    tone = np.stack([v[:-1, :-1], v[:-1, 1:], v[1:, 1:], v[1:, :-1]], axis=2).reshape(-1, 4).mean(axis=1)
    keep = ~np.isnan(tone)
    quads, tone = quads[keep], tone[keep]
    ramp = LinearSegmentedColormap.from_list("t", ["#1f6fb5", "#74bfd0", "#f4ecd4", "#f58b5b", "#d41f3a"])
    rgb = ramp(np.interp(tone, [-0.2, 0.8, 2.2], [0, 0.5, 1]))[:, :3]
    normal = np.cross(quads[:, 2] - quads[:, 0], quads[:, 3] - quads[:, 1])
    normal /= np.linalg.norm(normal, axis=1, keepdims=True)
    centre = quads.mean(axis=1)

    tilt = np.deg2rad(20)

    def project(q, turn):
        """Orthographic view from `tilt` above the horizon: screen x, screen y, distance away."""
        x = q[..., 0] * np.cos(turn) - q[..., 1] * np.sin(turn)
        y = q[..., 0] * np.sin(turn) + q[..., 1] * np.cos(turn)
        return x, q[..., 2] * np.cos(tilt) + y * np.sin(tilt), y * np.cos(tilt) - q[..., 2] * np.sin(tilt)

    fig = plt.figure(figsize=(5.6, 6.0))
    ax = fig.add_axes([0, 0.03, 1, 0.9])
    ax.set_xlim(-2.0, 2.0)
    ax.set_ylim(-1.75, 2.0)
    ax.set_aspect("equal")
    ax.axis("off")
    surface = PolyCollection([], linewidths=0.3)
    ax.add_collection(surface)
    # a new year gets the black line once it has 3 weeks; until then last year keeps it
    top = n - 1 if np.isfinite(grid.to_numpy()[-1]).sum() >= 3 else n - 2
    newest = place(v[top], top, np.arange(53))
    limit = place(1.5, top, np.arange(53))
    (limit_line,) = ax.plot([], [], color="#222222", lw=1.2, ls="--")
    (newest_line,) = ax.plot([], [], color="#222222", lw=2.4)
    rim = place(2.6, top, np.arange(12) * 52 / 12 + 2)
    months = [ax.text(0, 0, m, ha="center", va="center", fontsize=11, zorder=5,
                      path_effects=[withStroke(linewidth=3, foreground="white")]) for m in MONTHS[1]]
    for y in range(int(np.ceil(years[0] / 20)) * 20, years[-1] + 1, 20):
        z = ((y - years[0]) / n - 0.5) * height * np.cos(tilt)
        ax.text(1.97, z, str(y), ha="right", va="center", fontsize=11, color="#555555")
    fig.text(0.5, 0.95, "Global temperature above 1850-1900, week by week", ha="center", fontsize=13)
    fig.text(0.02, 0.025, f"wider and redder = warmer\nblack line: {years[top]}{" so far" if top == n - 1 else ""}\ndashed: +1.5 °C", ha="left", fontsize=11,
             color="#222222")
    fig.text(0.99, 0.01, f"ERA5 via Copernicus · {SOURCE}", ha="right", fontsize=8.5, color="#777777")

    def frame(turn):
        x, y, _ = project(quads, turn)
        order = np.argsort(-project(centre, turn)[2])
        nx, ny, away = project(normal, turn)
        flip = np.where(away > 0, -1, 1)  # light the side that faces the viewer
        light = 0.74 + 0.26 * np.clip(flip * (-0.45 * nx + 0.6 * ny - 0.66 * away), 0, 1)
        face = (rgb * light[:, None])[order]
        surface.set_verts(np.stack([x, y], axis=-1)[order])
        surface.set_facecolor(face)
        surface.set_edgecolor(face * 0.93)
        for line, q in ((newest_line, newest), (limit_line, limit)):
            line.set_data(*project(q, turn)[:2])
        mx, my, away = project(rim, turn)
        for t, a, b, far in zip(months, mx, my, away - away.mean()):
            t.set_position((a, b))
            t.set_color("#767676" if far > 0.4 else "#222222")
        fig.canvas.draw()
        return Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[..., :3].copy())

    # one palette of 96 colours and no dithering: 1.9 MB instead of the 3.2 MB PillowWriter makes
    fig.set_dpi(80)
    pics = [frame(turn) for turn in np.linspace(0, 2 * np.pi, 60, endpoint=False)]
    w, h = pics[0].size
    sheet = Image.new("RGB", (w * 6, h))
    for i, p in enumerate(pics[::10]):
        sheet.paste(p, (i * w, 0))
    palette = sheet.quantize(96)
    colours = np.array(palette.getpalette()).reshape(-1, 3)
    colours[colours.min(axis=1) > 244] = 255  # the background stays pure white
    palette.putpalette(colours.astype("u1").tobytes())
    pics = [p.quantize(palette=palette, dither=Image.Dither.NONE) for p in pics]
    pics[0].save(out / "tower.gif", save_all=True, append_images=pics[1:], duration=120, loop=0)
    plt.close(fig)


def sea_ice_gif(out: Path) -> None:
    """This year's Arctic and Antarctic sea ice drawn week by week over every year since 1979."""
    every = pd.read_csv(DATA / "sea_ice_extent_daily.csv", parse_dates=["date"])
    ice = every[every.date.dt.year >= 1979]  # grey lines: complete years only
    y = ice_year(ice)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    fig.subplots_adjust(left=0.07, right=0.98, top=0.84, bottom=0.1, wspace=0.18)  # fixed frame
    cur, lines, rank_txt = {}, {}, {}
    for ax, hemi, name in zip(axes, ("north", "south"), ("Arctic", "Antarctic")):
        h = ice[ice.hemisphere == hemi].dropna(subset=["extent_mkm2"])
        h = h.assign(doy=h.date.dt.dayofyear)
        for _, g in h[h.date.dt.year < y].groupby(h.date.dt.year):
            ax.plot(g.doy, g.extent_mkm2, color=GREY, lw=0.6, alpha=0.7)
        cur[hemi] = h[h.date.dt.year == y].set_index("doy")
        (lines[hemi],) = ax.plot([], [], color=RED, lw=2.8, label=str(y))
        # in the corner the lines leave empty: low in the Arctic, high in the Antarctic
        rank_txt[hemi] = ax.text(0.03, 0.06 if hemi == "north" else 0.9, "", transform=ax.transAxes,
                                 fontsize=12, color=RED, fontweight="bold")
        ax.set_xlim(1, 366)
        ax.set_xticks([1, 91, 182, 274], ["Jan", "Apr", "Jul", "Oct"])
        ax.set_title(name)
        ax.set_ylabel("Million km²")
    axes[0].legend(loc="upper right", frameon=False)
    stamp = fig.text(0.5, 0.93, "", ha="center", fontsize=16, fontweight="bold")
    fig.text(0.99, 0.01, f"NSIDC Sea Ice Index · {SOURCE}", ha="right", fontsize=8, color="#777777")
    last = int(max(cur["north"].index.max(), cur["south"].index.max()))
    steps = list(range(7, last + 1, 7)) + ([last] if last % 7 else [])

    def frame(d):
        for hemi in ("north", "south"):
            c = cur[hemi][cur[hemi].index <= d]
            lines[hemi].set_data(c.index, c.extent_mkm2)
            if len(c) and not np.isnan(c.rank_lowest_for_day.iloc[-1]):
                # the rank counts every year with a value on the date, 1978 included
                n = years_on_record(every[every.hemisphere == hemi], "extent_mkm2", c.date.iloc[-1])
                rank_txt[hemi].set_text(f"{lowest(int(c.rank_lowest_for_day.iloc[-1]))} of {n} years for the date")
        stamp.set_text(f"{y}: " + (pd.Timestamp(y, 1, 1) + pd.Timedelta(days=d - 1)).strftime("%d %b"))
        return []

    FuncAnimation(fig, frame, frames=steps + [steps[-1]] * 10, blit=False).save(
        out / "sea_ice_year.gif", writer=PillowWriter(fps=8), dpi=80)
    plt.close(fig)


def main() -> None:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for draw in (today_card, spiral_gif, tower_gif, race_gif, sea_ice_gif, air_chart, sea_ice_chart, sst_chart, co2_chart):
        draw(out)
    web_pages.static_files(out)
    web_pages.tower_data(out, DATA)
    globe_gif(out, DATA)
    for p in sorted(out.iterdir()):
        print(f"{p.name}: {p.stat().st_size / 1e3:.0f} kB")


if __name__ == "__main__":
    main()
