"""Make scripts/sst_normal_1991_2020.npz, the 1991-2020 normal behind globe.gif. Run once, by hand.

Usage: python scripts/make_sst_normal.py [cache.npy]

Downloads NCEI's final OISST v2.1 daily files for every 5th calendar day of 1991-2020 (73 days x 30
years, about 3.5 GB in passing, a few minutes), averages the 30 years, thins the 0.25 degree grid to
0.5 degrees and fits each cell's year with a mean and HARMONICS sine/cosine pairs. The anomaly field
in NCEI's own files is not used because its base period is 1971-2000, not the 1991-2020 of data/.
"""
from __future__ import annotations

import sys
import time
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent / "sst_normal_1991_2020.npz"
URL = ("https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr/"
       "{d:%Y%m}/oisst-avhrr-v02r01.{d:%Y%m%d}.nc")
DAYS = pd.date_range("2001-01-01", periods=73, freq="5D")  # a year without 29 February
HARMONICS = 4
SCALE = 1000  # stored as int16 thousandths of a degree
NORMAL_SHAPE = (1 + 2 * HARMONICS, 360, 720)


def halve(x: np.ndarray) -> np.ndarray:
    """0.25 to 0.5 degrees: mean of the sea cells of each 2 x 2 block, NaN where all four are land."""
    b = np.stack([x[..., i::2, j::2] for i in (0, 1) for j in (0, 1)])
    n = (~np.isnan(b)).sum(axis=0)
    return np.where(n > 0, np.nansum(b, axis=0) / np.maximum(n, 1), np.nan)


def terms(year_part) -> np.ndarray:
    """1, cos, sin, cos 2, sin 2 ... for a position in the year between 0 and 1."""
    a = 2 * np.pi * np.asarray(year_part, dtype=float)
    return np.stack([np.ones_like(a)] + [f(k * a) for k in range(1, HARMONICS + 1) for f in (np.cos, np.sin)], axis=-1)


def year_part(day: pd.Timestamp) -> float:
    """Position in a 365-day year; 29 February counts as 28 February, as in data/."""
    d = 28 if (day.month, day.day) == (2, 29) else day.day
    return (pd.Timestamp(2001, day.month, d).dayofyear - 1) / 365


def one_day(md: pd.Timestamp) -> np.ndarray:
    import netCDF4
    total = 0.0
    for y in range(1991, 2021):
        url = URL.format(d=md.replace(year=y))
        for attempt in range(5):
            try:
                with urllib.request.urlopen(url, timeout=60) as r:
                    raw = r.read()
                with netCDF4.Dataset("m", memory=raw) as ds:
                    total = total + np.ma.filled(ds["sst"][0, 0].astype("f8"), np.nan)
                break
            except OSError as e:
                if attempt == 4:
                    raise
                print(f"{url}: {e}; retrying", flush=True)
                time.sleep(5 * (attempt + 1))
    return halve(total / 30)


def main() -> None:
    cache = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if cache and cache.exists():
        normal = np.load(cache)
    else:
        with ProcessPoolExecutor(6) as pool:
            normal = np.stack(list(pool.map(one_day, DAYS)))
        if cache:
            np.save(cache, normal)
    x = terms([year_part(d) for d in DAYS])
    flat = normal.reshape(len(DAYS), -1)
    sea = ~np.isnan(flat).any(axis=0)
    coef = np.full((x.shape[1], flat.shape[1]), np.nan)
    coef[:, sea], *_ = np.linalg.lstsq(x, flat[:, sea], rcond=None)
    left = flat[:, sea] - x @ coef[:, sea]
    print(f"{sea.sum()} sea cells, fit residual sd {left.std():.3f} C")
    stored = np.where(np.isnan(coef), -32768, np.rint(coef * SCALE))
    assert np.abs(stored[:, sea]).max() < 32767
    np.savez_compressed(OUT, coef=stored.reshape(-1, *normal.shape[1:]).astype("i2"))
    print(OUT, f"{OUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
