"""The two pages people can turn by hand (GitHub Pages serves the `charts` branch): the static files
of web/ plus today's data next to them.

tower.json: weekly means of air temperature, sea surface temperature and sea ice, one record per year.
grid.png + globe.json: the map that globe.gif shows, and the regional numbers of the same 7 days."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

WEB = Path(__file__).resolve().parent.parent / "web"
SERIES = (("air", "air_temperature_daily.csv", None, "global_2t_anom_preindustrial",
           "global_2t_anom_preindustrial", "global_rank_warmest_for_day"),
          ("sst", "sst_daily.csv", None, "world_60s_60n_anom_1991_2020",
           "world_60s_60n_anom_1991_2020", "world_60s_60n_rank_warmest_for_day"),
          ("n", "sea_ice_extent_daily.csv", "north", "extent_mkm2", "extent_anom_1991_2020_mkm2", "rank_lowest_for_day"),
          ("s", "sea_ice_extent_daily.csv", "south", "extent_mkm2", "extent_anom_1991_2020_mkm2", "rank_lowest_for_day"))
REGIONS = ("nino12_0_10s_90w_80w", "nino3_5n_5s_150w_90w", "nino34_5n_5s_170w_120w", "tropics_20s_20n",
           "world_60s_60n", "north_atlantic_0_60n_0_80w")
NINO = "nino34_5n_5s_170w_120w"


def static_files(out: Path) -> None:
    for p in WEB.iterdir():
        shutil.copy(p, out / p.name)
    (out / ".nojekyll").touch()  # serve the files as they are


def series(df: pd.DataFrame, val: str, anom: str, rank: str) -> dict:
    """Weekly means by year (a week needs 3 days; week 52 takes the last days of the year), and the last day."""
    df = df.dropna(subset=[val])
    year, week = df.date.dt.year, ((df.date.dt.dayofyear - 1) // 7).clip(upper=51)
    years = range(int(year.min()), int(year.max()) + 1)

    def table(col):
        g = df.groupby([year, week])[col]
        t = g.mean().where(g.size() >= 3).unstack().reindex(index=years, columns=range(52))
        return [[None if np.isnan(x) else round(float(x), 2) for x in r] for r in t.to_numpy()]
    last = df.iloc[-1]
    same_day = (df.date.dt.month == last.date.month) & (df.date.dt.day == last.date.day)
    d = {"Y": list(years), "V": table(val), "last": {"date": f"{last.date:%Y-%m-%d}", "v": round(float(last[val]), 2),
         "rank": None if pd.isna(last[rank]) else int(last[rank]), "of": int(same_day.sum())}}
    if anom != val:
        d["A"] = table(anom)
    return d


def tower_data(out: Path, data: Path) -> None:
    res, files = {}, {}
    for key, name, hemi, *cols in SERIES:
        if name not in files:
            files[name] = pd.read_csv(data / name, parse_dates=["date"], low_memory=False)
        df = files[name]
        res[key] = series(df if hemi is None else df[df.hemisphere == hemi], *cols)
    (out / "tower.json").write_text(json.dumps(res, separators=(",", ":")))


def globe_numbers(table: pd.DataFrame, rows: pd.DataFrame) -> dict:
    """Means over the days of `rows`, and where Nino 3.4 ranks among the same calendar days of each year
    that has all of them."""
    col = "{}_anom_1991_2020".format
    days = rows.date.dt.strftime("%m-%d")
    days = days[days != "02-29"]  # only leap years have it
    t = table[table.date.dt.strftime("%m-%d").isin(days)]
    # days that run over New Year belong to the year they end in
    over = rows.date.iloc[0].year != rows.date.iloc[-1].year
    g = t.groupby(t.date.dt.year + (over & (t.date.dt.month == 12)))[col(NINO)]
    years = g.mean()[g.count() == len(days)]
    now = years[rows.date.iloc[-1].year]
    others = years.drop(rows.date.iloc[-1].year)
    return {"from": f"{rows.date.iloc[0]:%Y-%m-%d}", "to": f"{rows.date.iloc[-1]:%Y-%m-%d}",
            "regions": {k: round(float(rows[col(k)].mean()), 2) for k in REGIONS},
            "rank": int((others > now).sum()) + 1, "of": len(years),
            "top": [int(others.idxmax()), round(float(others.max()), 2)]}


def globe_data(out: Path, table: pd.DataFrame, rows: pd.DataFrame, anom: np.ndarray, ice: np.ndarray) -> None:
    """grid.png is 0.25 degrees, north first, from 0E. Red: (difference + 12) / 24, green: land, blue: ice share."""
    from PIL import Image

    from globe import finer, inland
    sea = ~np.isnan(anom)
    a = np.clip((finer(inland(anom), 2) + 12) / 24, 0, 1)
    land = finer(sea.astype(float), 2) < 0.5
    px = np.stack([a, land, finer(np.nan_to_num(ice), 2).clip(0, 1)], axis=-1)
    Image.fromarray(np.rint(px * 255).astype("u1")[::-1]).save(out / "grid.png", optimize=True)
    w = np.cos(np.deg2rad(np.arange(-89.75, 90, 0.5)))[:, None] * sea
    d = globe_numbers(table, rows) | {"warmer": round(float((w * (np.nan_to_num(anom) > 0)).sum() / w.sum()), 3)}
    (out / "globe.json").write_text(json.dumps(d))
