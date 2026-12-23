"""Generate notebooks/climate-3d/climate-3d.ipynb (run once; the notebook is committed and pushed to Kaggle)."""
import json
from pathlib import Path

cells = []


def md(s):
    cells.append({"cell_type": "markdown", "id": f"c{len(cells):02d}", "metadata": {}, "source": s.strip("\n")})


def code(s):
    cells.append({"cell_type": "code", "id": f"c{len(cells):02d}", "metadata": {}, "execution_count": None,
                  "outputs": [], "source": s.strip("\n")})


md("""
# Climate in 3D: towers you can turn

Daily climate records have two clocks in them: the season and the year. A flat chart has to give one of them up. In 3D both fit, so this notebook builds four shapes from the daily-updated **Earth Vital Signs** dataset:

1. **A temperature tower.** One ring per year, stacked upwards from 1940, wider where the world was warmer.
2. **Two sea ice towers.** The Arctic and the Antarctic side by side, wider where there was more ice.
3. **An El Niño landscape.** The tropical Pacific by year and season, where every El Niño is a ridge.
4. **The path of the climate.** CO2, temperature and Arctic sea ice as one line through space.

**Drag to turn, scroll or pinch to zoom, hover to read a value.** The numbers printed under the headings are computed when the notebook runs (Copy & Edit and run it for the latest data). Build code and checks: https://github.com/yasumorishima/earth-vital-signs
""")

code("""
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from plotly.subplots import make_subplots

if Path("/kaggle/input").exists():
    pio.renderers.default = "kaggle"   # Plotly picks its Colab output here, which stays blank on a Kaggle page

found = sorted(Path("/kaggle/input").glob("**/air_temperature_daily.csv")) + [
    p / "air_temperature_daily.csv" for p in (Path("../../data"), Path("../data"), Path("data"))]
DATA = next(p.parent for p in found if p.exists())

air = pd.read_csv(DATA / "air_temperature_daily.csv", parse_dates=["date"])
ice = pd.read_csv(DATA / "sea_ice_extent_daily.csv", parse_dates=["date"])
sst = pd.read_csv(DATA / "sst_daily.csv", parse_dates=["date"], low_memory=False)
panel = pd.read_csv(DATA / "climate_monthly_panel.csv", parse_dates=["date"]).set_index("date")

WARM = [[0, "#1f6fb5"], [0.25, "#74bfd0"], [0.5, "#f4ecd4"], [0.75, "#f58b5b"], [1, "#d41f3a"]]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def weekly(df, col):
    \"\"\"Year x week table of weekly means. A week needs 3 days (sea ice was measured every other day
    before 1987). Column 52 repeats the next year's first week, which joins each ring to the next.\"\"\"
    df = df.dropna(subset=[col])
    week = ((df.date.dt.dayofyear - 1) // 7).clip(upper=51)
    g = df.groupby([df.date.dt.year, week])[col]
    t = g.mean().where(g.size() >= 3).unstack()
    t = t.reindex(index=range(t.index.min(), t.index.max() + 1), columns=range(52))
    t[52] = t[0].shift(-1)
    return t


def ring(value, year, week, base, scale):
    \"\"\"Radius = base + scale * value, angle = time of year (clockwise seen from above), height = year.\"\"\"
    a = 2 * np.pi * np.asarray(week) / 52
    r = base + scale * np.asarray(value, dtype=float)
    return r * np.sin(a), r * np.cos(a), np.asarray(year) + np.asarray(week) / 52


def tower(shape, colour, base, scale, cmin, cmax, unit, diff=None, **surface):
    \"\"\"One turning surface: `shape` sets the radius, `colour` the colour.\"\"\"
    years, weeks = shape.index.to_numpy()[:, None], np.arange(53)[None, :]
    x, y, z = ring(shape.to_numpy(), years, weeks, base, scale)
    z = np.broadcast_to(z, x.shape)
    text = np.full(shape.shape, "", dtype=object)
    for i, j in np.ndindex(shape.shape):
        year, w = shape.index[i] + j // 52, j % 52   # column 52 is the next year's first week
        text[i, j] = f"Week of {pd.Timestamp(year, 1, 1) + pd.Timedelta(days=7 * w):%d %b %Y}<br>{shape.iat[i, j]:.2f} {unit}"
        if diff is not None:
            text[i, j] += f"<br>{diff.iat[i, j]:+.2f} vs normal"
    return go.Surface(x=x, y=y, z=z, surfacecolor=colour.to_numpy(), colorscale=WARM, cmin=cmin, cmax=cmax,
                      text=text.astype(str), hoverinfo="text", connectgaps=False,
                      lighting=dict(ambient=0.88, diffuse=0.3, specular=0.03), **surface)


def month_labels(radius, year):
    a = 2 * np.pi * (np.arange(12) + 0.5) / 12
    return go.Scatter3d(x=radius * np.sin(a), y=radius * np.cos(a), z=np.full(12, year), mode="text", text=MONTHS,
                        textfont=dict(size=12, color="#555"), hoverinfo="skip", showlegend=False)


def year_labels(radius, years):
    \"\"\"Years written beside the tower: axis labels fall outside a narrow figure.\"\"\"
    k = -radius / np.sqrt(2)   # left of the tower as it first appears (a negative radius: right)
    return go.Scatter3d(x=np.full(len(years), k), y=np.full(len(years), k), z=years, mode="text", text=[str(y) for y in years],
                        textfont=dict(size=12, color="#222"), hoverinfo="skip", showlegend=False)


def bar(title, **kw):
    \"\"\"A colour bar under the figure, so that a phone keeps the full width for the shape.\"\"\"
    return dict(title=dict(text=title, side="top"), orientation="h", x=0.5, y=0, yanchor="top", len=0.8, thickness=12, **kw)


def title(text):
    return dict(text=text, x=0.02, y=0.98, yanchor="top", font=dict(size=15))


HIDE = dict(visible=False)
def scene(limit, zmin, zmax, far=1.0):
    return dict(xaxis=dict(range=[-limit, limit], **HIDE), yaxis=dict(range=[-limit, limit], **HIDE),
                zaxis=dict(title="", range=[zmin, zmax], showbackground=False, gridcolor="#ddd", nticks=8, showticklabels=False),
                aspectmode="manual", aspectratio=dict(x=1, y=1, z=1.15),
                camera=dict(eye=dict(x=1.35 * far, y=-1.35 * far, z=0.75 * far)))


print("air to", air.date.max().date(), "| sea ice to", ice.date.max().date(), "| sst to", sst.date.max().date())
""")

md("""
## 1. The temperature tower

Each ring is one year, January to December, going round like a clock. The distance from the centre is the global mean air temperature **above the 1850-1900 level** (ERA5, weekly means), so a warmer week pushes the wall outwards (the centre line itself stands for -1 °C). The black line is the latest year and the dashed ring marks **+1.5 °C**.

A week, or even a year, outside the dashed ring is not a breach of the Paris Agreement, which is about warming averaged over some 20 years.
""")

code("""
T = weekly(air, "global_2t_anom_preindustrial")
BASE, SCALE = 1.0, 1.0   # +1 C moves the wall out by one unit; -1 C would be the centre
last = int(T.index[-1])
top = np.arange(53)

fig = go.Figure(tower(T, T, BASE, SCALE, -0.2, 1.8, "°C above 1850-1900",
                      colorbar=bar("°C above 1850-1900")))
x, y, z = ring(T.loc[last], last, top, BASE, SCALE)
fig.add_scatter3d(x=x, y=y, z=z, mode="lines", line=dict(color="black", width=7), name=str(last), hoverinfo="skip")
x, y, z = ring(np.full(53, 1.5), last, top, BASE, SCALE)
fig.add_scatter3d(x=x, y=y, z=z, mode="lines", line=dict(color="black", width=4, dash="dash"), name="+1.5 °C",
                  hoverinfo="skip")
fig.add_trace(month_labels(3.6, last + 1))
fig.add_trace(year_labels(2.9, list(range(1940, last, 20))))
fig.update_layout(title=title("Global air temperature, 1940 to today:<br>wider is warmer"), height=680,
                  scene=scene(3.7, 1940, last + 2, far=1.15), margin=dict(l=0, r=0, t=60, b=70), legend=dict(x=0, y=1))
fig.show()

d = air.dropna(subset=["global_2t_anom_preindustrial"])
by_decade = d.groupby(d.date.dt.year // 10 * 10).global_2t_anom_preindustrial.mean()
print("Mean width of the tower by decade (C above 1850-1900):")
print("  ".join(f"{k}s {v:+.2f}" for k, v in by_decade.items()))
wk = T.drop(columns=52)
over = (wk > 1.5).sum(axis=1)[lambda s: s > 0]
print("Weeks outside the +1.5 C ring:", ", ".join(f"{k}: {v} of {wk.loc[k].count()}" for k, v in over.items()))
""")

md("""
## 2. Two sea ice towers

Here the distance from the centre is the **sea ice extent itself**, so the towers breathe with the seasons: each is lopsided towards its own late winter (March in the Arctic, September in the Antarctic). The colour is the difference from the 1991-2020 normal for the date: **red is less ice than normal, blue is more**. Both use the same scale.

Holes in the wall are weeks without enough measurements, such as the satellite gap from December 1987 to January 1988.
""")

code("""
fig = make_subplots(rows=1, cols=2, specs=[[{"type": "surface"}, {"type": "surface"}]],
                    subplot_titles=("Arctic", "Antarctic"), horizontal_spacing=0.02)
for col, hemi in enumerate(("north", "south"), start=1):
    h = ice[ice.hemisphere == hemi]
    E, A = weekly(h, "extent_mkm2"), weekly(h, "extent_anom_1991_2020_mkm2")
    # the colour scale is reversed, so that less ice is red
    fig.add_trace(tower(E, -A, 0.0, 1.0, -2.4, 2.4, "million km²", diff=A, showscale=col == 2,
                        colorbar=bar("Difference from normal (million km²)", tickvals=[-2, -1, 0, 1, 2],
                                     ticktext=["+2", "+1", "0", "-1", "-2"])), 1, col)
    y1 = int(E.index[-1])
    x, y, z = ring(E.loc[y1], y1, np.arange(53), 0.0, 1.0)
    fig.add_trace(go.Scatter3d(x=x, y=y, z=z, mode="lines", line=dict(color="black", width=6), name=str(y1),
                               hoverinfo="skip", showlegend=col == 1), 1, col)
    fig.add_trace(month_labels(22, y1 + 1), 1, col)
    fig.add_trace(year_labels(20.5 if col == 1 else -20.5, list(range(1980, y1, 10))), 1, col)
    full = h[h.date.dt.year.between(1979, y1 - 1)].groupby(h.date.dt.year).extent_anom_1991_2020_mkm2.mean()
    name = {"north": "Arctic", "south": "Antarctic"}[hemi]
    print(f"{name}: mean difference from normal, first 10 full years {full.iloc[:10].mean():+.2f}, "
          f"last 10 {full.iloc[-10:].mean():+.2f} million km2; least ice in {full.idxmin()} ({full.min():+.2f})")
fig.update_layout(title=title("Sea ice since 1978:<br>wider is more ice"), height=600, scene=scene(23, 1978, y1 + 2, far=1.7),
                  scene2=scene(23, 1978, y1 + 2, far=1.7), margin=dict(l=0, r=0, t=90, b=70), legend=dict(x=0, y=1))
fig.show()
""")

md("""
## 3. The El Niño landscape

The same table, laid flat: the season runs from left to right, the years from back to front, and the height is the sea surface temperature of the **Niño 3.4** box (5°N-5°S, 170-120°W) **relative to its 1991-2020 normal** for the date. An El Niño is a red ridge and a La Niña a blue trench. Because these events usually peak around the turn of the year, a ridge often leaves on the right (December) and comes back on the left (January) one row further on.

These are weekly values against a fixed normal. NOAA's official event definitions use three-month means and need the threshold to hold for several seasons, so a single high week here is not by itself an El Niño.
""")

code("""
N = weekly(sst, "nino34_5n_5s_170w_120w_anom_1991_2020").drop(columns=52)
start = pd.to_datetime(N.index.astype(str) + "-01-01")
text = [[f"Week of {s + pd.Timedelta(days=7 * w):%d %b %Y}<br>{v:+.2f} °C" for w, v in enumerate(row)]
        for s, row in zip(start, N.to_numpy())]
fig = go.Figure(go.Surface(x=np.arange(52), y=N.index, z=N, colorscale=WARM, cmin=-3, cmax=3, text=np.array(text), hoverinfo="text",
                           colorbar=bar("°C above or below normal"),
                           lighting=dict(ambient=0.85, diffuse=0.35, specular=0.03)))
y1 = int(N.index[-1])
fig.add_scatter3d(x=np.arange(52), y=np.full(52, y1), z=N.loc[y1], mode="lines", line=dict(color="black", width=7),
                  name=str(y1), hoverinfo="skip")
fig.update_layout(title=title("Niño 3.4 sea surface temperature against normal:<br>ridges are El Niño"), height=640, showlegend=True,
                  scene=dict(xaxis=dict(title="", tickvals=[2 + 52 / 12 * k for k in range(0, 12, 2)], ticktext=MONTHS[::2]),
                             yaxis=dict(title="", autorange="reversed"), zaxis=dict(title="°C vs normal"),
                             aspectmode="manual", aspectratio=dict(x=1.1, y=1.6, z=0.5),
                             camera=dict(eye=dict(x=-0.88, y=-2.75, z=1.8))),
                  margin=dict(l=0, r=0, t=60, b=70), legend=dict(x=0, y=1))
fig.show()

peak = N.stack().groupby(level=0).max().nlargest(6)
print("Years with the warmest single weeks (C above normal):", ", ".join(f"{k} {v:+.2f}" for k, v in peak.items()))
""")

md("""
## 4. The path of the climate

One point per month, each a **12-month running mean** so that the seasons cancel: CO2 at Mauna Loa, global air temperature above 1850-1900, and Arctic sea ice extent against its normal. The line starts when satellite sea ice data begin and moves through the three quantities at once.

A line that drifts the same way in all three does not by itself show what causes what. The causes are established by physics and by other evidence, not by this picture.
""")

code("""
cols = {"co2_mlo_ppm": "co2", "air_temp_global_anom_preindustrial": "temp", "sea_ice_north_anom_mkm2": "ice"}
P = panel[list(cols)].rename(columns=cols).asfreq("MS").rolling(12, min_periods=12).mean().dropna()
when = P.index.year + (P.index.month - 1) / 12

fig = go.Figure(go.Scatter3d(x=P.co2, y=P.temp, z=P.ice, mode="lines+markers",
                             marker=dict(size=3.5, color=when, colorscale="Viridis",
                                         colorbar=bar("Year", tickformat="d")),
                             line=dict(color="#999", width=3), showlegend=False, hoverinfo="text",
                             text=[f"12 months to {t:%b %Y}<br>CO2 {r.co2:.1f} ppm<br>{r.temp:+.2f} °C<br>"
                                   f"Arctic ice {r.ice:+.2f} million km²" for t, r in P.iterrows()]))
ends = P.iloc[[0, -1]]
fig.add_scatter3d(x=ends.co2, y=ends.temp, z=ends.ice, mode="markers+text", marker=dict(size=7, color="black"),
                  text=[f"{t:%b %Y}" for t in ends.index], textposition="top center", showlegend=False, hoverinfo="skip")
fig.update_layout(title=title("CO2, temperature and Arctic sea ice<br>as one path"), height=640,
                  scene=dict(xaxis_title="CO2 (ppm)", yaxis_title="°C above 1850-1900", zaxis_title="Arctic ice vs normal (million km²)",
                             aspectmode="cube", camera=dict(eye=dict(x=2.25, y=-2.4, z=1.05))),
                  margin=dict(l=0, r=0, t=60, b=70))
fig.show()
a, b = P.iloc[0], P.iloc[-1]
print(f"From the 12 months to {P.index[0]:%b %Y} to the 12 months to {P.index[-1]:%b %Y}: CO2 {b.co2 - a.co2:+.0f} ppm, "
      f"temperature {b.temp - a.temp:+.2f} C, Arctic sea ice {b.ice - a.ice:+.2f} million km2")
""")

md("""
## Notes

- Weeks are counted from 1 January; the 52nd takes the last 8 or 9 days of the year. The latest year stops at its last week with at least 3 days.
- Colours stop at the ends of their scales, so weeks beyond them all show the same red or blue.
- A tower's surface also joins neighbouring years. Between two rings it is an interpolation, not a measurement.
- 3D is good for the overall shape and poor for reading exact values: near things look larger, and the front hides the back. Use the hover text, or the flat charts in the other notebooks, for numbers.
- The most recent days of ERA5 and about the last three weeks of sea surface temperature are preliminary and may change.
- Data: ERA5 (Copernicus / ECMWF), NOAA OISST v2.1, NSIDC Sea Ice Index, NOAA GML CO2. Sources and citations: see the dataset page.
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 5}
out = Path(__file__).resolve().parent.parent / "notebooks" / "climate-3d"
out.mkdir(parents=True, exist_ok=True)
(out / "climate-3d.ipynb").write_text(json.dumps(nb, indent=1) + "\n", encoding="utf-8")
meta = {
    "id": "yasunorim/climate-in-3d-towers-you-can-turn",
    "title": "Climate in 3D: towers you can turn",
    "code_file": "climate-3d.ipynb", "language": "python", "kernel_type": "notebook", "is_private": False,
    "enable_gpu": False, "enable_tpu": False, "enable_internet": False,
    "dataset_sources": ["yasunorim/earth-vital-signs-daily"], "competition_sources": [], "kernel_sources": [],
    "model_sources": [], "keywords": ["earth and nature", "environment", "time series analysis", "data visualization"],
}
(out / "kernel-metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
print("wrote", out)
