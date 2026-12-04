"""Generate notebooks/el-nino/el-nino.ipynb (run once; the notebook is committed and re-run on Kaggle after
every daily dataset version)."""
import json
from pathlib import Path

cells = []


def md(s):
    cells.append({"cell_type": "markdown", "id": f"c{len(cells):02d}", "metadata": {}, "source": s.strip("\n")})


def code(s):
    cells.append({"cell_type": "code", "id": f"c{len(cells):02d}", "metadata": {}, "execution_count": None,
                  "outputs": [], "source": s.strip("\n")})


md("""
# El Niño 2026: how strong is it, and how much warmer will it make the world?

A strong El Niño is under way in the tropical Pacific. This notebook uses the daily-updated **Earth Vital Signs** dataset to answer three questions, each with the measurement spelled out first:

1. **How strong is it?** Its peak so far, ranked against every El Niño since 1950 by NOAA's Oceanic Niño Index (ONI), and against every event since 1981 by the daily Niño 3.4 sea surface temperature.
2. **How much does El Niño move global temperature?** A small regression model of the monthly global air temperature (ERA5) on El Niño, CO2 and the Sun, fitted on 1958 onwards, and the temperature with El Niño taken out.
3. **What does that imply for the coming months?** The El Niño contribution that is already "in the pipeline" (global temperature follows El Niño by a few months), plus scenarios in which this event fades the way earlier strong ones did.

The notebook is re-run about once a week on the latest version of the dataset, so every number below is computed from the data as of its last run; the text never hard-codes a result. Build code and checks: https://github.com/yasumorishima/earth-vital-signs
""")

code("""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

found = sorted(Path("/kaggle/input").glob("**/climate_monthly_panel.csv")) + [
    p / "climate_monthly_panel.csv" for p in (Path("../../data"), Path("../data"), Path("data"))]
DATA = next(p.parent for p in found if p.exists())

panel = pd.read_csv(DATA / "climate_monthly_panel.csv", parse_dates=["date"]).set_index("date")
enso = pd.read_csv(DATA / "enso_monthly.csv", parse_dates=["date"])
sst = pd.read_csv(DATA / "sst_daily.csv", parse_dates=["date"], low_memory=False,
                  usecols=["date", "nino34_5n_5s_170w_120w_anom_1991_2020"]).set_index("date").iloc[:, 0]

plt.rcParams.update({"axes.titlesize": 16, "axes.labelsize": 14, "xtick.labelsize": 12,
                     "ytick.labelsize": 12, "legend.fontsize": 12,
                     "axes.spines.top": False, "axes.spines.right": False})
GREY, RED, BLUE, BLACK, ORANGE = "#c8c8c8", "#d62728", "#1f77b4", "#333333", "#ff7f0e"
rng = np.random.default_rng(0)

print("ONI through", enso.dropna(subset=["oni_anom"]).date.max().strftime("%Y-%m"),
      "(" + enso.dropna(subset=["oni_anom"]).season.iloc[-1] + ")",
      "| daily Niño 3.4 through", sst.dropna().index.max().date(),
      "| monthly air temperature through", panel.air_temp_global_anom.last_valid_index().strftime("%Y-%m"))
""")

md("""
## 1. How strong is it?

**What is measured.** Two rulers, which do not agree exactly:

- **ONI** (NOAA CPC, ERSST v6): the 3-month running mean of the Niño 3.4 SST anomaly. Each row is dated by the middle month of its season (ASO -> September). An El Niño *episode* is NOAA's rule: ONI >= +0.5 C for at least five overlapping seasons (`oni_episode`). Peaks are compared over 1950 onwards.
- **Daily Niño 3.4** (NOAA OISST, anomaly from 1991-2020), smoothed with a 30-day mean. Available from September 1981, so it covers fewer events, but it runs to a few days ago.

An episode that is still running has not necessarily peaked: strong El Niños usually peak between November and January.
""")

code("""
e = enso.dropna(subset=["oni_anom"]).reset_index(drop=True)
run = (e.oni_episode != e.oni_episode.shift()).cumsum()
eps = (e[e.oni_episode == "el_nino"].groupby(run[e.oni_episode == "el_nino"])
       .agg(start=("date", "min"), end=("date", "max"), peak_oni=("oni_anom", "max"), peak_roni=("roni_anom", "max")))
eps["ongoing"] = eps.end == e.date.max()
peak_month = e.loc[e.groupby(run).oni_anom.idxmax()].set_index(run[e.groupby(run).oni_anom.idxmax()])
eps["peak_season"] = [f"{peak_month.loc[i, 'season']} {peak_month.loc[i, 'date'].year}" for i in eps.index]
# label an episode by its season: the peak month's year if the peak is in Jul-Dec, else the year before
peak_dates = [peak_month.loc[i, "date"] for i in eps.index]
eps["label"] = [f"{y}-{str(y + 1)[2:]}" for y in (d.year if d.month >= 7 else d.year - 1 for d in peak_dates)]
eps["label"] = eps.label.where(~eps.label.duplicated(keep=False), eps.label + " (" + eps.start.dt.strftime("%Y-%m") + ")")
eps = eps.sort_values("peak_oni", ascending=False).reset_index(drop=True)
eps.index = eps.index + 1
now = eps[eps.ongoing]

n34 = sst.dropna().rolling(30).mean()
oisst_peaks = []
for _, r in eps[eps.start >= "1981-09-01"].iterrows():
    w = n34[r.start - pd.DateOffset(months=1): r.end + pd.DateOffset(months=2)]
    oisst_peaks.append((r.label, w.max(), w.idxmax(), r.ongoing))
oisst_peaks = pd.DataFrame(oisst_peaks, columns=["label", "peak_30d_nino34", "on", "ongoing"]).sort_values(
    "peak_30d_nino34", ascending=False).reset_index(drop=True)
oisst_peaks.index = oisst_peaks.index + 1
""")

md("""
### The race, week by week

The five strongest El Niños since 1981 by the daily Niño 3.4 30-day mean, replayed one week at a time from January of the onset year to the following June. The running event is the red line; it stops at the latest day in the dataset. The labels at the line ends give each event's value on that date.
""")

code("""
import base64
from matplotlib.animation import FuncAnimation, PillowWriter
from IPython.display import HTML, display

race = {}
for d in oisst_peaks.on.head(5):
    y = d.year if d.month >= 7 else d.year - 1
    w = n34[f"{y}-01-01": f"{y + 1}-06-30"]
    race[y] = pd.Series(w.values, index=(w.index - pd.Timestamp(f"{y}-01-01")).days)
cur_year = max(race)
cur_running = bool(oisst_peaks.ongoing.head(5).any())
span = max(s.index.max() for s in race.values())
palette = [GREY, "#9467bd", "#2ca02c", ORANGE, BLUE]

fig, ax = plt.subplots(figsize=(9, 5.2))
fig.subplots_adjust(left=0.1, right=0.86, top=0.88, bottom=0.1)  # fixed frame: nothing moves between frames
ax.set_xlim(0, span); ax.set_ylim(min(s.min() for s in race.values()) - 0.2, max(s.max() for s in race.values()) + 0.4)
ticks = pd.date_range("2001-01-01", "2002-06-01", freq="2MS")
ax.set_xticks((ticks - pd.Timestamp("2001-01-01")).days, [t.strftime("%b") for t in ticks])
ax.axhline(0.5, color=BLACK, lw=0.8, ls=":")
ax.set_ylabel("Niño 3.4 anomaly, 30-day mean (C)")
ax.set_title("The strongest El Niños since 1981, week by week")
lines, tags = {}, {}
for k, (y, s) in enumerate(sorted(race.items())):
    now_line = cur_running and y == cur_year
    col = RED if now_line else palette[k % len(palette)]
    (lines[y],) = ax.plot([], [], color=col, lw=3.2 if now_line else 1.8)
    tags[y] = ax.text(0, 0, "", color=col, fontsize=11, fontweight="bold" if now_line else "normal",
                      va="center", clip_on=False)
stamp = ax.text(0.03, 0.92, "", transform=ax.transAxes, fontsize=18, fontweight="bold", color=BLACK)
steps = list(range(14, int(span) + 1, 7)) + [int(span)]


GAP = 0.06 * (ax.get_ylim()[1] - ax.get_ylim()[0])  # labels at least this far apart vertically


def frame(d):
    ends = []
    for y, s in race.items():
        part = s[s.index <= d]
        lines[y].set_data(part.index, part.values)
        if len(part):
            ends.append([part.values[-1], y, part.index[-1]])
            tags[y].set_text(f"{y}-{str(y + 1)[2:]} {part.values[-1]:+.1f}")
    ends.sort()
    for i in range(1, len(ends)):  # push overlapping labels upwards
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + GAP)
    for v, y, x in ends:
        tags[y].set_position((x + 4, v))
    stamp.set_text(min(pd.Timestamp("2001-01-01") + pd.Timedelta(days=d), pd.Timestamp("2001-06-30")).strftime("%d %b")
                   if d > 300 else (pd.Timestamp("2001-01-01") + pd.Timedelta(days=d)).strftime("%d %b"))
    return list(lines.values()) + list(tags.values()) + [stamp]


anim = FuncAnimation(fig, frame, frames=steps + [steps[-1]] * 8, blit=False)
anim.save("el_nino_race.gif", writer=PillowWriter(fps=8), dpi=80)
plt.close(fig)
b = base64.b64encode(Path("el_nino_race.gif").read_bytes()).decode()
display(HTML(f'<img src="data:image/gif;base64,{b}">'))
print(f"el_nino_race.gif: {Path('el_nino_race.gif').stat().st_size / 1e6:.2f} MB, {len(steps) + 8} frames at 8 fps")
""")

code("""
show = eps.head(10)[["label", "peak_season", "peak_oni", "peak_roni", "ongoing"]]
print("El Niño episodes by peak ONI (1950 onwards):")
print(show.to_string(float_format=lambda v: f"{v:+.2f}"))
print()
print("El Niño episodes since 1981 by peak 30-day mean of daily Niño 3.4 (OISST):")
print(oisst_peaks.assign(on=oisst_peaks.on.dt.date).to_string(float_format=lambda v: f"{v:+.2f}"))

if len(now):
    r = now.iloc[0]
    rank_oni = int(now.index[0])
    rank_oisst = int(oisst_peaks.index[oisst_peaks.ongoing][0])
    print()
    print(f"The {r.label} El Niño (still running) is so far #{rank_oni} of {len(eps)} episodes by ONI "
          f"(peak {r.peak_oni:+.2f} C in {r.peak_season}) and #{rank_oisst} of {len(oisst_peaks)} since 1981 "
          f"by the daily Niño 3.4 30-day mean.")
""")

md("""
The two rulers can rank the event differently, so the next cell measures how far apart they are. OISST's Niño 3.4 averaged over the same three months as each ONI season should track ONI closely; the cell shows the typical difference since 2000 and the difference for the latest seasons. A gap well outside the typical range means the ranking depends on which ruler you pick, and both are worth quoting.
""")

code("""
m = sst.resample("MS").agg(["mean", "count"])
m_full = m["mean"].where(m["count"] >= 0.9 * m.index.days_in_month)
oisst_3m = m_full.rolling(3, center=True).mean().rename("oisst_3m")
cal = pd.concat([e.set_index("date").oni_anom, oisst_3m], axis=1).dropna()
cal = cal[cal.index >= "2000-01-01"]
slope, icpt = np.polyfit(cal.oisst_3m, cal.oni_anom, 1)
gap = cal.oni_anom - (slope * cal.oisst_3m + icpt)
print(f"ONI = {slope:.3f} x OISST 3-month mean {icpt:+.3f}   (fitted 2000-{cal.index[-1].year}, {len(cal)} seasons)")
print(f"typical gap (sd of ONI minus the fitted line): {gap.std():.2f} C")
print("latest seasons, ONI minus the fitted line:")
print(gap.tail(6).rename(lambda d: d.strftime("%Y-%m")).round(2).to_string())

fig, ax = plt.subplots(figsize=(13, 5.5))
start_years = sorted({d.year if d.month >= 7 else d.year - 1 for d in oisst_peaks.on.head(5)})
cols = [GREY, "#9467bd", "#2ca02c", ORANGE, BLUE, "#8c564b"]
for k, y in enumerate(start_years):
    w = n34[f"{y}-01-01": f"{y + 1}-06-30"]
    x = (w.index - pd.Timestamp(f"{y}-01-01")).days
    cur = y == n34.index.max().year or (y == n34.index.max().year - 1 and n34.index.max().month <= 6)
    ax.plot(x, w.values, color=RED if cur else cols[k % len(cols)], lw=3 if cur else 1.8,
            label=f"{y}-{str(y + 1)[2:]}" + (" (now)" if cur else ""))
ticks = pd.date_range("2001-01-01", "2002-06-01", freq="2MS")
ax.set_xticks((ticks - pd.Timestamp("2001-01-01")).days, [t.strftime("%b") for t in ticks])
ax.axhline(0.5, color=BLACK, lw=0.8, ls=":")
ax.set_ylabel("Niño 3.4 anomaly, 30-day mean (C)")
ax.set_title("The strongest El Niños since 1981, January of the onset year to the next June")
ax.legend(frameon=False, loc="upper left")
plt.tight_layout(); plt.show()
""")

md("""
## 2. How much does El Niño move global temperature?

**What is measured.** The monthly global mean 2 m air temperature anomaly from ERA5 (`air_temp_global_anom`, relative to 1991-2020) is fitted by least squares on 1958 onwards with

`T(t) = a + b * ONI(t - L) + c * F_CO2(t) + d * TSI(t) + residual`

- `ONI(t - L)`: El Niño, with global temperature lagging by `L` months; `L` is the lag that fits best among 0-6 months.
- `F_CO2 = 5.35 ln(CO2 / 278)` W/m2 from the 12-month trailing mean of Mauna Loa CO2. It stands in for **all** long-term human forcing (other greenhouse gases and aerosols move with it), so `c` is an effective sensitivity of this fit, not the climate sensitivity.
- `TSI`: total solar irradiance (the 11-year solar cycle). Months after the last TSI value use the mean of its last 12 months.

This is a statistical decomposition in the spirit of Foster & Rahmstorf (2011), not a physical attribution. Volcanic eruptions are missing from the model, so their cooling shows up in the residual. Residuals are autocorrelated, so the uncertainty ranges (5-95%) come from a moving-block bootstrap (24-month blocks), not from the textbook OLS formula.
""")

code("""
co2_12 = panel.co2_mlo_ppm.rolling(12).mean()
f_co2 = (5.35 * np.log(co2_12 / 278)).rename("f_co2")
tsi = panel.tsi_wm2.copy()
tsi_last = tsi.last_valid_index()
tsi_fill = tsi.dropna().iloc[-12:].mean()
oni = e.set_index("date").oni_anom
T = panel.air_temp_global_anom


def design(lag, idx):
    X = pd.DataFrame({"enso": oni.shift(lag, freq="MS").reindex(idx),
                      "co2": f_co2.reindex(idx),
                      "tsi": tsi.reindex(idx).where(idx <= tsi_last, tsi_fill)}, index=idx)
    return X


def fit(y, X):
    A = np.c_[np.ones(len(X)), X.values]
    beta, *_ = np.linalg.lstsq(A, y, rcond=None)
    return beta


rows = []
for lag in range(0, 7):
    X = design(lag, T.index)
    d = pd.concat([T, X], axis=1).dropna()
    beta = fit(d.iloc[:, 0].values, d.iloc[:, 1:])
    res = d.iloc[:, 0].values - np.c_[np.ones(len(d)), d.iloc[:, 1:].values] @ beta
    rows.append((lag, 1 - res.var() / d.iloc[:, 0].var(), res.std(), len(d)))
lagtab = pd.DataFrame(rows, columns=["lag_months", "R2", "residual_sd", "months"]).set_index("lag_months")
L = int(lagtab.R2.idxmax())
print(lagtab.round(3).to_string())
print(f"best lag L = {L} months")

X = design(L, T.index)
D = pd.concat([T.rename("T"), X], axis=1).dropna()
beta = fit(D["T"].values, D[["enso", "co2", "tsi"]])
A = np.c_[np.ones(len(D)), D[["enso", "co2", "tsi"]].values]
D["fit"] = A @ beta
D["resid"] = D["T"] - D["fit"]
print(f"fitted {D.index[0]:%Y-%m} to {D.index[-1]:%Y-%m} ({len(D)} months)")

# moving-block bootstrap of the coefficients
B, block = 500, 24
n = len(D)
starts = np.arange(n - block + 1)
boot = np.empty((B, 4))
for i in range(B):
    idx = np.concatenate([np.arange(s, s + block) for s in rng.choice(starts, n // block + 1)])[:n]
    boot[i] = fit(D["T"].values[idx], D[["enso", "co2", "tsi"]].iloc[idx])
lo, hi = np.percentile(boot, [5, 95], axis=0)
coef = pd.DataFrame({"estimate": beta, "p5": lo, "p95": hi},
                    index=["intercept", "b: C per C of ONI", "c: C per W/m2 (CO2 proxy)", "d: C per W/m2 of TSI"])
print(coef.iloc[1:].round(3).to_string())
print(f"An ONI of +2.0 adds about {2 * beta[1]:+.2f} C ({2 * lo[1]:+.2f} to {2 * hi[1]:+.2f}) to global "
      f"temperature {L} months later, relative to a neutral Pacific.")
""")

md("""
The lower panel is the same temperature with the El Niño and solar terms removed (`T - b * ONI(t - L) - d * (TSI - mean TSI)`): what is left is the long-term rise plus everything the model does not explain. Big El Niño years such as 1998 and 2016 stand out much less once El Niño is taken out. The dotted lines mark the three large volcanic eruptions of the period (Agung 1963, El Chichón 1982, Pinatubo 1991), which the model does not include; the cooling after them stays in the adjusted series.
""")

code("""
D["enso_part"] = beta[1] * D.enso
D["tsi_part"] = beta[3] * (D.tsi - D.tsi.mean())
D["adjusted"] = D["T"] - D.enso_part - D.tsi_part
annual = D[["T", "adjusted"]].groupby(D.index.year).agg(["mean", "count"])
annual = pd.DataFrame({k: annual[(k, "mean")].where(annual[(k, "count")] == 12) for k in ["T", "adjusted"]}).dropna()

fig, axes = plt.subplots(2, 1, figsize=(13, 9), sharex=True, sharey=True)
axes[0].plot(D.index, D["T"], color=GREY, lw=1, label="observed (monthly)")
axes[0].plot(D.index, D["fit"], color=RED, lw=1.5, label="model")
axes[0].set_title(f"Global air temperature anomaly (vs 1991-2020) and the model, R2 = {lagtab.R2[L]:.2f}")
axes[1].plot(D.index, D["adjusted"], color=GREY, lw=1, label="El Niño and Sun removed (monthly)")
axes[1].plot(pd.to_datetime(annual.index.astype(str) + "-07-01"), annual.adjusted, "o-", color=BLUE, lw=2,
             ms=4, label="annual mean, El Niño and Sun removed")
axes[1].set_title("The same temperature with El Niño and the solar cycle taken out")
for ax in axes:
    for y, name in [(1963.2, "Agung"), (1982.3, "El Chichón"), (1991.45, "Pinatubo")]:
        ax.axvline(pd.Timestamp(f"{int(y)}-{int(round((y % 1) * 12)) + 1:02d}-01"), color=BLACK, ls=":", lw=1)
    ax.set_ylabel("C")
    ax.legend(frameon=False, loc="upper left")
axes[1].text(pd.Timestamp("1991-08-01"), axes[1].get_ylim()[0] + 0.05, " Pinatubo", fontsize=11)
plt.tight_layout(); plt.show()

top_obs = annual["T"].sort_values(ascending=False).head(5)
top_adj = annual["adjusted"].sort_values(ascending=False).head(5)
print("Warmest complete years, observed:            ", ", ".join(f"{y} ({v:+.2f})" for y, v in top_obs.items()))
print("Warmest complete years, El Niño/Sun removed:", ", ".join(f"{y} ({v:+.2f})" for y, v in top_adj.items()))
""")

md("""
## 3. What each El Niño added, and the 2023-24 jump

**What is measured.** For each El Niño episode since 1958, the largest 12-month mean of the El Niño term `b * ONI(t - L)` reached during the episode and the following year: roughly how much that event lifted a year's global temperature compared with a neutral Pacific. The ongoing event is shown with the ONI values available so far.

Then the much-discussed jump from 2022 to mid-2023 / mid-2024 is split into the model's parts: the change in the 12-month mean from calendar 2022 to July 2023 - June 2024.
""")

code("""
ens = beta[1] * oni.shift(L, freq="MS")
ens12 = ens.rolling(12).mean()
contrib = []
for _, r in eps[eps.start >= D.index[0]].iterrows():
    w = ens12[r.start: r.end + pd.DateOffset(months=12 + L)]
    contrib.append((r.label, r.peak_oni, w.max(), r.ongoing))
contrib = pd.DataFrame(contrib, columns=["episode", "peak_oni", "enso_12m", "ongoing"]).sort_values("enso_12m")

fig, ax = plt.subplots(figsize=(11, 0.42 * len(contrib) + 1.2))
ax.barh(contrib.episode + np.where(contrib.ongoing, " (so far)", ""), contrib.enso_12m,
        color=[RED if o else ORANGE for o in contrib.ongoing])
for y, v in enumerate(contrib.enso_12m):
    ax.text(v + 0.003, y, f"{v:+.2f}", va="center", fontsize=11)
ax.set_xlabel("largest 12-month mean of the El Niño term (C)")
ax.set_title("How much each El Niño lifted global temperature (model estimate)")
plt.tight_layout(); plt.show()

a, b = slice("2022-01-01", "2022-12-01"), slice("2023-07-01", "2024-06-01")
parts = {"observed change": D["T"][b].mean() - D["T"][a].mean(),
         "El Niño (b * ONI)": D.enso_part[b].mean() - D.enso_part[a].mean(),
         "CO2 proxy (c * F)": beta[2] * (D.co2[b].mean() - D.co2[a].mean()),
         "Sun (d * TSI)": D.tsi_part[b].mean() - D.tsi_part[a].mean(),
         "not explained (residual)": D.resid[b].mean() - D.resid[a].mean()}
bs = {"El Niño (b * ONI)": boot[:, 1] * (D.enso[b].mean() - D.enso[a].mean()),
      "CO2 proxy (c * F)": boot[:, 2] * (D.co2[b].mean() - D.co2[a].mean()),
      "Sun (d * TSI)": boot[:, 3] * (D.tsi[b].mean() - D.tsi[a].mean())}
print("Change from 2022 to Jul 2023 - Jun 2024 (C):")
for k, v in parts.items():
    rng_txt = f"   (5-95%: {np.percentile(bs[k], 5):+.3f} to {np.percentile(bs[k], 95):+.3f})" if k in bs else ""
    print(f"  {k:26s} {v:+.3f}{rng_txt}")
print(f"For scale, the residual's typical month-to-month size (sd) is {D.resid.std():.2f} C; "
      f"its 12-month means have sd {D.resid.rolling(12).mean().std():.2f} C.")
""")

md("""
Whether the "not explained" part is unusual depends on that last line: if it is several times the usual size of 12-month residuals, the 2023-24 warmth was more than El Niño, CO2 and the Sun can account for in this model. Candidate explanations discussed in the literature (lower sulphur emissions from shipping, the Hunga Tonga eruption, low cloud changes) are not in this dataset, so the notebook does not rank them.

## 4. The coming months

**What is measured.** Because global temperature follows El Niño by `L` months, the ONI values already published fix the El Niño term `L` months ahead. Beyond that, two extensions, both labelled as such:

- **OISST estimate of the next ONI seasons.** The daily Niño 3.4 averaged over complete months, converted to ONI with the line fitted in section 1. Because the two rulers currently disagree (section 1), the estimate is shown both as fitted and shifted by the latest ONI-minus-OISST gap.
- **Analog scenarios.** From the latest known ONI, the ONI is carried forward with the month-by-month change seen in the same calendar months of the strongest earlier El Niños. These are "if it fades like that one" scenarios, not forecasts.

Each path gives the model's expected global temperature (CO2 proxy extended with its trend over the last 24 months, Sun held at its recent mean). The shaded band adds the model's 5-95% monthly residual range. It is compared with the warmest earlier value for each calendar month. The last cell also shows how far the observed months are from the model, because a strong event can run ahead of what this simple model explains.
""")

code("""
last_oni = oni.last_valid_index()
oni_known = oni.dropna()

# OISST-based estimate of ONI for seasons after the last published one
est = (slope * oisst_3m + icpt)[lambda s: s.index > last_oni].dropna()
gap_now = gap.iloc[-1]
print(f"last published ONI: {oni_known.iloc[-1]:+.2f} ({last_oni:%Y-%m}); "
      f"OISST estimate for later seasons: " + ", ".join(f"{d:%Y-%m} {v:+.2f}" for d, v in est.items())
      + f"; shifted by the latest gap ({gap_now:+.2f}): " + ", ".join(f"{v + gap_now:+.2f}" for v in est.values))

# analog paths: same calendar months in the strongest earlier episodes
H = 6
analogs = {}
for _, r in eps[(~eps.ongoing)].head(4).iterrows():
    base = pd.Timestamp(year=r.start.year + (last_oni.month < r.start.month), month=last_oni.month, day=1)
    path = oni.reindex(pd.date_range(base, periods=H + 1, freq="MS"))
    if path.notna().all():
        analogs[r.label] = oni_known.iloc[-1] + (path.values[1:] - path.values[0])
future = pd.date_range(last_oni + pd.DateOffset(months=1), periods=H, freq="MS")

f_hist = f_co2.dropna()
trend = np.polyfit(np.arange(24), f_hist.iloc[-24:].values, 1)


def expected(month, oni_path):
    src = oni_path.get(month - pd.DateOffset(months=L), np.nan)
    k = (month.year - f_hist.index[-1].year) * 12 + month.month - f_hist.index[-1].month
    f = f_co2.get(month, np.nan)
    if np.isnan(f):
        f = np.polyval(trend, 23 + k)
    t = tsi.get(month, np.nan) if month <= tsi_last else tsi_fill
    return beta[0] + beta[1] * src + beta[2] * f + beta[3] * t


months = pd.date_range(T.last_valid_index() - pd.DateOffset(months=11), last_oni + pd.DateOffset(months=L + H),
                       freq="MS")
paths = {"published ONI only": oni_known}
paths["published + OISST estimate"] = pd.concat([oni_known, est])
paths["published + OISST estimate, gap-shifted"] = pd.concat([oni_known, est + gap_now])
for k, v in analogs.items():
    paths[f"fades like {k}"] = pd.concat([oni_known, pd.Series(v, index=future)])
E = pd.DataFrame({k: [expected(mo, p) for mo in months] for k, p in paths.items()}, index=months)
q5, q95 = np.percentile(D.resid, [5, 95])
Tobs = T.dropna()
record = pd.Series([Tobs[(Tobs.index.month == mo.month) & (Tobs.index < mo)].max() for mo in months], index=months)

fig, ax = plt.subplots(figsize=(13, 6))
obs = T[months[0]:].dropna()
ax.plot(obs.index, obs.values, "o-", color=BLACK, lw=2, label="observed")
ax.plot(months, record.values, "_", color=RED, ms=22, mew=3,
        label="warmest earlier value for that calendar month")
ax.plot(E.index, E["published ONI only"], color=BLUE, lw=3, label=f"model, published ONI (lag {L} months)")
band = E.drop(columns=["published ONI only"])
ax.fill_between(E.index, band.min(axis=1) + q5, band.max(axis=1) + q95, color=BLUE, alpha=0.12,
                label="all paths, plus 5-95% monthly residual")
for k in band.columns:
    ax.plot(E.index, band[k], color=BLUE, lw=1, alpha=0.6, ls="--" if k.startswith("fades") else ":")
ax.axvline(last_oni + pd.DateOffset(months=L) + pd.Timedelta(days=15), color=GREY, lw=1)
ax.set_ylabel("global air temperature anomaly vs 1991-2020 (C)")
ax.set_title("Global temperature: observed, the model, and El Niño paths for the coming months")
ax.legend(frameon=False, loc="upper left", fontsize=11)
plt.tight_layout(); plt.show()

tab = pd.DataFrame({"observed": T.reindex(months), "record_before": record,
                    "model_low": band.min(axis=1) + q5, "model_central": E["published ONI only"].fillna(band.median(axis=1)),
                    "model_high": band.max(axis=1) + q95}, index=months)
tab = tab[tab.index > T.last_valid_index()]
tab["record_inside_range"] = (tab.record_before >= tab.model_low) & (tab.record_before <= tab.model_high)
tab.index = tab.index.strftime("%Y-%m")
print(tab.round(2).to_string())
sd = D.resid.std()
print("Model residuals (observed minus model) of the latest months, in C and in residual sd:")
print(", ".join(f"{d:%Y-%m} {v:+.2f} ({v / sd:+.1f} sd)" for d, v in D.resid.iloc[-6:].items()))
lastobs = T.last_valid_index()
if lastobs not in D.index:
    v = T[lastobs] - expected(lastobs, oni_known)
    print(f"{lastobs:%Y-%m} (outside the fit because CO2 is not out yet): {v:+.2f} ({v / sd:+.1f} sd)")
r3 = D.resid.iloc[-3:].mean()
print(f"Mean of the last 3 fitted months: {r3:+.2f} C. "
      + ("The observed temperature is running well above what El Niño, CO2 and the Sun explain in this model "
         "(as in 2023), and the band above does not carry that excess forward."
         if r3 > 2 * D.resid.rolling(3).mean().std() else
         "That is within the usual size of 3-month residuals."))
""")

md("""
## Notes

- **Two rulers for El Niño.** ONI (ERSST v6) and OISST Niño 3.4 are different SST analyses. Section 1 shows how far apart they are now; when the gap is well beyond its usual size, quote both rankings instead of picking one. ONI also changed from ERSST v5 to v6 in 2026 (DJF 1950: -1.5 -> -1.32), so do not mix ONI peaks quoted from older tables with the ones here.
- **Ranks of a running event are provisional.** The ongoing episode's peak can still grow, and the last two ONI seasons and the most recent ~2 weeks of OISST are still revised by their producers.
- **The model is deliberately small.** It has no volcanic, aerosol or other-gas terms; the CO2 proxy absorbs the long-term human forcing as a whole. Use the El Niño coefficient and the decomposition as a description of the 1958-today record, not as a physical attribution. The ERA5 values of the latest month are preliminary.
- **The coming-months chart is not a forecast of the whole climate.** It shows what this regression implies for the El Niño part under stated paths. Ranges overlap the record whenever `record_inside_range` is True: then "a new monthly record" is possible but not settled.
- Data: NOAA CPC (ONI), NOAA OISST v2.1 via PSL (Niño 3.4), ERA5 via Copernicus Climate Pulse (air temperature), NOAA GML and Scripps (CO2), NOAA NCEI / LASP (TSI). Please cite the original producers as listed in the dataset description.
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 5}
out = Path("notebooks/el-nino/el-nino.ipynb")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
meta = {
    "id": "yasunorim/el-nino-2026-how-strong-and-how-much-warmer",
    "title": "El Nino 2026: how strong, and how much warmer?",
    "code_file": "el-nino.ipynb",
    "language": "python",
    "kernel_type": "notebook",
    "is_private": False,
    "enable_gpu": False,
    "enable_tpu": False,
    "enable_internet": False,
    "dataset_sources": ["yasunorim/earth-vital-signs-daily"],
    "competition_sources": [],
    "kernel_sources": [],
    "model_sources": [],
    "keywords": ["earth and nature", "environment", "time series analysis", "data visualization"],
}
(out.parent / "kernel-metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
print("wrote", out)
