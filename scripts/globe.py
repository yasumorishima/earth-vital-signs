"""globe.gif for the README: the ocean's difference from normal on a turning Earth.

data/ holds regional means only, so the map comes from NCEI's OISST v2.1 grids for the last 7 days of
data/sst_daily.csv, averaged to even out the weather of single days. It is drawn only if each day's
regional means equal that table's row, so the globe never disagrees with the published numbers. If a
file cannot be had or does not match, the
globe already on the `charts` branch is kept and a line starting with KEPT is printed, which
scripts/source_alert.py turns into an issue. The normal is scripts/sst_normal_1991_2020.npz
(made once by make_sst_normal.py).
"""
from __future__ import annotations

import http.client
import io
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

import build
import web_pages
from make_sst_normal import OUT as NORMAL, SCALE, URL, halve, terms, year_part

OLD = "https://raw.githubusercontent.com/yasumorishima/earth-vital-signs/charts/"
MAX_AGE = 14         # days a kept globe may lag the table before it needs action
DAYS = 7
SIZE, TILT = 400, 12  # globe diameter in pixels, degrees north the viewer looks down from
STOPS = [(-5, "#123f7c"), (-2.5, "#5fa3cf"), (0, "#efe9dc"), (2.5, "#e98a5e"), (5, "#a3122f")]
LAND, ICE = (110, 115, 118), (255, 255, 255)
SHADES = 0.72 + 0.28 * np.arange(9) / 8  # darker towards the rim, in steps
FINER = 3            # the map is smoothed to 1/6 degree before colouring, for even coastlines
START = -135         # the first frame faces the eastern Pacific, where El Nino shows


def fetch(url: str, tries: int = 2, limit: float = 90) -> bytes:
    """At most `limit` seconds a try, however slowly the server sends (urlopen's timeout is per read):
    this is a picture, and must not hold the run up."""
    for n in range(1, tries + 1):
        try:
            end, parts = time.monotonic() + limit, []
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": build.UA}),
                                        timeout=limit / 3) as r:
                while part := r.read1(1 << 16):
                    parts.append(part)
                    if time.monotonic() > end:
                        raise TimeoutError(f"not finished after {limit:.0f} s")
                if r.length:
                    raise http.client.IncompleteRead(b"", r.length)
            return b"".join(parts)
        except (OSError, http.client.HTTPException) as e:
            if n == tries or (isinstance(e, urllib.error.HTTPError) and e.code == 404):
                raise
            print(f"{url}: {e}; retrying", flush=True)
            time.sleep(10 * n)


def day_file(day: pd.Timestamp, get=fetch) -> bytes:
    url = URL.format(d=day)
    try:
        return get(url.removesuffix(".nc") + "_preliminary.nc")
    except urllib.error.HTTPError as e:  # NCEI renames a day's file once it is final
        if e.code != 404:
            raise
        return get(url)


def read_grid(raw: bytes) -> tuple[np.ndarray, np.ndarray]:
    """(sea surface temperature, sea ice share), 0.25 degrees, south first, from 0E."""
    import netCDF4
    with netCDF4.Dataset("m", memory=raw) as ds:
        return tuple(np.ma.filled(ds[v][0, 0].astype("f8"), np.nan) for v in ("sst", "ice"))


def check_day(sst: np.ndarray, row: pd.Series) -> None:
    lat, lon = np.arange(-89.875, 90, 0.25), np.arange(0.125, 360, 0.25)
    for k, v in build.region_means(np.ma.masked_invalid(sst), lat, lon).items():
        if not abs(v - row[k]) < 0.005:
            raise ValueError(f"{k}: grid {v:.4f}, table {row[k]:.4f}")


def anomaly(sst: np.ndarray, day: pd.Timestamp) -> np.ndarray:
    """Difference from the 1991-2020 normal of the calendar day, 0.5 degrees."""
    coef = np.load(NORMAL)["coef"]
    normal = np.tensordot(terms(year_part(day)), np.where(coef == -32768, np.nan, coef / SCALE), 1)
    return halve(sst) - normal


def week_map(rows: pd.DataFrame, get=fetch) -> tuple[np.ndarray, np.ndarray]:
    """Mean difference from normal and mean ice share over the days of `rows`, each checked first."""
    with ThreadPoolExecutor(4) as pool:
        files = list(pool.map(lambda d: day_file(d, get), rows.date))
    anom = ice = 0.0
    for (_, row), raw in zip(rows.iterrows(), files):
        sst, share = read_grid(raw)
        check_day(sst, row)
        anom = anom + anomaly(sst, row.date) / len(rows)
        ice = ice + np.nan_to_num(share) / len(rows)
    return anom, halve(ice)


def view(turn: float, size: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Latitude, longitude and height towards the viewer of each pixel of a size x size picture of
    the globe with longitude `turn` in the middle; NaN outside the disc."""
    c = (np.arange(size) + 0.5) * 2 / size - 1
    x, y = np.meshgrid(c, -c)
    r2 = x**2 + y**2
    z = np.sqrt(np.where(r2 <= 1, 1 - r2, np.nan))
    s, o = np.sin(np.deg2rad(TILT)), np.cos(np.deg2rad(TILT))
    lat = np.rad2deg(np.arcsin(np.clip(y * o + z * s, -1, 1)))
    return lat, (turn + np.rad2deg(np.arctan2(x, z * o - y * s))) % 360, z


def screen(lat, lon, turn: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The reverse: x and y in -1..1 (y up), and the height towards the viewer (hidden below 0)."""
    a, b, t = np.deg2rad(np.asarray(lon) - turn), np.deg2rad(lat), np.deg2rad(TILT)
    x, y, z = np.cos(b) * np.sin(a), np.sin(b) * np.ones_like(a), np.cos(b) * np.cos(a)
    return x, y * np.cos(t) - z * np.sin(t), y * np.sin(t) + z * np.cos(t)


def finer(x: np.ndarray, by: int = FINER) -> np.ndarray:
    """Linear interpolation of a global map (rows south to north, columns from 0E) to `by` times the cells."""
    for axis, wrap in ((0, False), (1, True)):
        n = x.shape[axis]
        pos = (np.arange(n * by) + 0.5) / by - 0.5
        lo = np.floor(pos).astype(int)
        part = (pos - lo).reshape((-1, 1) if axis == 0 else (1, -1))
        a, b = (lo % n, (lo + 1) % n) if wrap else (lo.clip(0, n - 1), (lo + 1).clip(0, n - 1))
        x = np.take(x, a, axis) * (1 - part) + np.take(x, b, axis) * part
    return x


def inland(anom: np.ndarray) -> np.ndarray:
    """Sea values carried a few cells inland, so that smoothing at a coast does not mix in land."""
    full = anom.copy()
    for _ in range(4):
        near = np.stack([np.roll(full, s, ax) for s, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1))])
        n = (~np.isnan(near)).sum(axis=0)
        full = np.where(np.isnan(full) & (n > 0), np.nansum(near, axis=0) / np.maximum(n, 1), full)
    return np.nan_to_num(full)


def smooth_map(anom: np.ndarray, ice: np.ndarray) -> np.ndarray:
    """The coloured map at the finer grid."""
    a = finer(inland(anom))
    a[finer((~np.isnan(anom)).astype(float)) < 0.5] = np.nan
    return paint(a, finer(np.nan_to_num(ice)))


def paint(anom: np.ndarray, ice: np.ndarray) -> np.ndarray:
    """RGB map: the anomaly in steps of half a degree (flat colours keep the GIF small and readable),
    sea ice from 15 % in white, land in grey."""
    level = np.clip(np.floor(np.nan_to_num(anom) * 2) / 2 + 0.25, -4.75, 4.75)
    at = [s for s, _ in STOPS]
    rgb = np.stack([np.interp(level, at, [int(h[i:i + 2], 16) for _, h in STOPS]) for i in (1, 3, 5)], axis=-1)
    rgb[np.nan_to_num(ice) >= 0.15] = ICE
    rgb[np.isnan(anom)] = LAND
    return rgb


def render(anom: np.ndarray, ice: np.ndarray, day: pd.Timestamp, frames: int = 45):
    """The frames as PIL images: a turning globe under a title, with a colour bar."""
    import matplotlib
    from PIL import Image, ImageDraw, ImageFont
    fonts = Path(matplotlib.get_data_path()) / "fonts" / "ttf"

    def font(n, bold=False):
        return ImageFont.truetype(str(fonts / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), n)
    w, h, top, left = 460, 550, 62, (460 - SIZE) // 2
    base = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(base)
    d.text((w / 2, 20), "How much warmer is the ocean than normal?", "#222222", font(17, True), "mm")
    d.text((w / 2, 44), f"mean of the {DAYS} days to {day.day} {day:%b %Y}, against 1991-2020", "#444444", font(14), "mm")
    bar = paint(np.arange(-4.75, 5, 0.5)[None], np.zeros((1, 20))).astype("u1")
    x0, y0, bw = 110, top + SIZE + 14, 240
    base.paste(Image.fromarray(bar).resize((bw, 13), Image.Resampling.NEAREST), (x0, y0))
    for k, txt in ((0, "-5 °C or less"), (0.5, "normal"), (1, "+5 °C or more")):
        d.text((x0 + k * bw, y0 + 24), txt, "#444444", font(13), "mm")
    d.text((w / 2, y0 + 43), "white: sea ice   grey: land", "#444444", font(13), "mm")
    d.text((w - 6, h - 8), "NOAA OISST · github.com/yasumorishima/earth-vital-signs", "#777777", font(10), "rm")

    rgb, fine = smooth_map(anom, ice), 2  # drawn at twice the size, then halved, for smooth edges
    out = []
    for turn in START - np.arange(frames) * 360 / frames:  # the Earth turns eastwards
        lat, lon, z = view(turn, SIZE * fine)
        on = ~np.isnan(z)
        pic = np.full((*z.shape, 3), 255.0)
        n, m = rgb.shape[:2]
        i, j = ((lat[on] + 90) * n / 180).astype(int).clip(0, n - 1), (lon[on] * m / 360).astype(int) % m
        pic[on] = rgb[i, j] * SHADES[np.round(z[on] ** 0.45 * 8).astype(int)][:, None]
        pic = pic.reshape(SIZE, fine, SIZE, fine, 3).mean(axis=(1, 3))
        im = base.copy()
        im.paste(Image.fromarray(np.rint(pic).astype("u1")), (left, top))
        d = ImageDraw.Draw(im)

        def at(la, lo):
            x, y, up = screen(la, lo, turn)
            return left + (1 + x) * SIZE / 2, top + (1 - y) * SIZE / 2, up
        # the Nino 3.4 box, 5N-5S 170W-120W, and its name
        lo = np.concatenate([np.arange(190, 241), np.full(11, 240), np.arange(240, 189, -1), np.full(11, 190)])
        la = np.concatenate([np.full(51, 5), np.arange(5, -6, -1), np.full(51, -5), np.arange(-5, 6)])
        x, y, up = at(la, lo)
        for k in range(len(lo) - 1):
            if up[k] > 0.05 and up[k + 1] > 0.05:
                d.line((x[k], y[k], x[k + 1], y[k + 1]), "#111111", 2)
        for name, a, b in (("El Niño watch area", -11, 215), ("Japan", 37, 138), ("Africa", 5, 20),
                           ("South America", -12, 300), ("North America", 45, 260), ("Australia", -25, 134),
                           ("Europe", 50, 15), ("India", 22, 78)):
            x, y, up = at(a, b)
            half = d.textlength(name, font(13, True)) / 2 + 4
            inside = np.hypot(abs(x - left - SIZE / 2) + half, abs(y - top - SIZE / 2) + 8) < SIZE / 2
            if up > 0.3 and inside:
                d.text((x, y), name, "#111111", font(13, True), "mm", stroke_width=2, stroke_fill="white")
        out.append(im)
    return out


def save(pics: list, day: pd.Timestamp, path: Path) -> None:
    """One palette for all frames: every map colour in every shade, plus greys for the text (a palette
    picked from the frames drops the rare dark blues). The date goes in the comment, for keep_old."""
    from PIL import Image
    flat = np.concatenate([paint(np.arange(-4.75, 5, 0.5)[None], np.zeros((1, 20)))[0], [LAND, ICE]])
    colours = np.concatenate([(flat[:, None] * SHADES[None, :, None]).reshape(-1, 3),
                              np.linspace(17, 255, 40)[:, None].repeat(3, axis=1)])
    pal = Image.new("P", (1, 1))
    pal.putpalette(np.rint(colours).astype("u1").tobytes())
    q = [p.quantize(palette=pal, dither=Image.Dither.NONE) for p in pics]
    q[0].save(path, save_all=True, append_images=q[1:], duration=[1500] + [160] * (len(q) - 1), loop=0,
              comment=f"{day:%Y-%m-%d}".encode())


def keep_old(path: Path, day: pd.Timestamp, get=fetch) -> str:
    """Keep the globe that is on the charts branch. Returns the message for the source-alert issue."""
    from PIL import Image
    try:
        raw = get(OLD + "globe.gif")
        old = pd.Timestamp(Image.open(io.BytesIO(raw)).info["comment"].decode())
    except Exception as e:
        print(f"no earlier globe.gif: {e}", flush=True)
        return "globe.gif(README の地球儀)を描けず、前の絵も取れなかった【対応が必要】"
    path.write_bytes(raw)
    try:  # the page that can be turned by hand shows the same days as the picture
        page = {name: get(OLD + name) for name in ("grid.png", "globe.json")}
        for name, body in page.items():
            (path.parent / name).write_bytes(body)
    except Exception as e:
        print(f"no earlier globe page data: {e}", flush=True)
        page = None
    late = "【対応が必要】" if (day - old).days > MAX_AGE else ""
    gone = "" if page else "。回せる地球儀のページは、次に描けるまで表示できない"
    return f"globe.gif(README の地球儀)を描けず、前の絵({old:%Y-%m-%d})を残した{gone}{late}"


def globe_gif(out: Path, data: Path, get=fetch) -> None:
    table = pd.read_csv(data / "sst_daily.csv", parse_dates=["date"], low_memory=False)
    rows = table.iloc[-DAYS:]
    day = rows.date.iloc[-1]
    try:
        anom, ice = week_map(rows, get)
        web_pages.globe_data(out, table, rows, anom, ice)
        save(render(anom, ice, day), day, out / "globe.gif")
    except Exception as e:  # the other charts must still be pushed
        print(f"globe.gif: {type(e).__name__}: {e}", flush=True)
        print("KEPT", keep_old(out / "globe.gif", day, get), flush=True)
