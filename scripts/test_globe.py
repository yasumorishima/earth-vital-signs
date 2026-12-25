"""Offline tests of globe.py: geometry, colours, the check against the table and the fallback.
Usage: python scripts/test_globe.py"""
import http.client
import http.server
import io
import sys
import threading
import time
import urllib.error

import numpy as np
import pandas as pd

import build
import globe
import web_pages
from make_sst_normal import NORMAL_SHAPE, halve, terms, year_part

ok = True


def check(name, good):
    global ok
    ok &= bool(good)
    print("PASS" if good else "FAIL", name)


# a pixel's latitude and longitude, put back on the screen, must land on that pixel
lat, lon, z = globe.view(-135, 200)
on = ~np.isnan(z)
x, y, up = globe.screen(lat[on], lon[on], -135)
c = (np.arange(200) + 0.5) / 100 - 1
px, py = np.meshgrid(c, -c)
check("view and screen are inverse", np.allclose(x, px[on], atol=1e-6) and np.allclose(y, py[on], atol=1e-6)
      and np.allclose(up, z[on], atol=1e-6))
x, y, up = globe.screen(0, 40, 30)
check("east is to the right", x > 0 and up > 0)
check("later frames show places further west, so the globe turns east", globe.screen(0, 0, 0)[0] < globe.screen(0, 0, -10)[0])

# colours: warm is red, cold is blue, land and ice are their own
p = globe.paint(np.array([[-9, 0.1, 9, np.nan, 0]]), np.array([[0, 0, 0, 0, 0.5]]))[0]
check("cold blue, warm red, land, ice", p[0][2] > p[0][0] and p[2][0] > p[2][2] and tuple(p[3]) == globe.LAND and tuple(p[4]) == globe.ICE)
g = globe.finer(np.arange(12.0).reshape(3, 4))
check("finer keeps the mean of a row and wraps at 0E", g.shape == (9, 12) and np.isclose(g[4].mean(), 5.5) and np.isclose(g[4, 0], 4 + 1))

check("29 February uses 28 February", year_part(pd.Timestamp("2024-02-29")) == year_part(pd.Timestamp("2023-02-28")))
check("after a 29 February the calendar day decides", year_part(pd.Timestamp("2024-12-22")) == year_part(pd.Timestamp("2026-12-22")))
check("halve ignores land", np.array_equal(halve(np.array([[1, np.nan], [3, np.nan]])), [[2.0]])
      and np.isnan(halve(np.full((2, 2), np.nan))).all())
coef = np.load(globe.NORMAL)["coef"]
check(f"stored normal {coef.shape}", coef.shape == NORMAL_SHAPE == (len(terms(0.0)), 360, 720))

# a made-up sea at 20 C everywhere: the check passes on the same numbers and fails on others
sst = np.full((720, 1440), 20.0)
row = pd.Series({k: 20.0 for k in build.REGIONS})


def refused(r):
    try:
        globe.check_day(sst, r)
    except ValueError:
        return True
    return False


check("grid equal to the table passes", not refused(row))
for k in build.REGIONS:
    if not refused(row.where(row.index != k, 20.01)):
        check(f"a table 0.01 C off in {k} is refused", False)
check("a table 0.01 C off in any region is refused", all(refused(row.where(row.index != k, 20.01)) for k in build.REGIONS))
check("an empty table value is refused", refused(row.where(row.index != "nino34_5n_5s_170w_120w", np.nan)))


# preliminary first, the final name only after a 404
def server(have):
    asked = []

    def get(url):
        asked.append(url.rsplit("/", 1)[1])
        if asked[-1] not in have:
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO())
        return b"found"
    return get, asked


for have in ("oisst-avhrr-v02r01.20261222_preliminary.nc", "oisst-avhrr-v02r01.20261222.nc"):
    get, asked = server([have])
    check(f"finds {have}", globe.day_file(pd.Timestamp("2026-12-22"), get) == b"found" and asked[-1] == have)


# a server that trickles must be given up on, and a cut download must not pass as whole
class Slow(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", "1000")
        self.end_headers()
        try:
            for _ in range(3 if self.path == "/cut" else 1000):
                self.wfile.write(b"x")
                self.wfile.flush()
                time.sleep(0.05)
        except OSError:
            pass

    def log_message(self, *a):
        pass


web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Slow)
threading.Thread(target=web.serve_forever, daemon=True).start()
for path, exc in (("slow", TimeoutError), ("cut", http.client.IncompleteRead)):
    t0 = time.monotonic()
    try:
        globe.fetch(f"http://127.0.0.1:{web.server_port}/{path}", tries=1, limit=1)
        got = None
    except Exception as e:
        got = type(e)
    check(f"{path} download is refused within the limit", got is exc and time.monotonic() - t0 < 3)

# the numbers beside the globe that turns by hand
def nino(last, special):
    """Nino 3.4 at 1.0 every day of 2000 to the last day, `special` in the days before it."""
    t = pd.DataFrame({"date": pd.date_range("2000-01-01", last)})
    for k in web_pages.REGIONS:
        t[k + "_anom_1991_2020"] = 1.0
    t.loc[t.index[-7:], web_pages.NINO + "_anom_1991_2020"] = special
    return web_pages.globe_numbers(t, t.iloc[-7:])


d = nino("2026-12-22", 2.0)
check("warmest of 27 years", (d["rank"], d["of"], d["regions"][web_pages.NINO]) == (1, 27, 2.0))
check("coldest of 27 years", nino("2026-12-22", 0.0)["rank"] == 27)
d = nino("2027-01-03", 0.0)
check(f"days over New Year count once a year {d['rank'], d['of']}", (d["rank"], d["of"]) == (27, 27))
d = nino("2024-03-02", 2.0)
check(f"a 29 February does not drop the other years {d['rank'], d['of']}", (d["rank"], d["of"]) == (1, 25))
t = pd.DataFrame({"date": pd.date_range("2000-01-01", "2001-01-09"), "v": 1.0, "rank": 1})
t.loc[t.date.between("2000-01-08", "2000-01-12"), "v"] = np.nan
s = web_pages.series(t, "v", "v", "rank")
check("weeks: 2 days are too few, 3 are enough, years are 52 weeks long", s["V"][0][1] is None and s["V"][0][2] == 1
      and len(s["V"][0]) == 52 and s["V"][1][:3] == [1, None, None] and s["last"]["of"] == 1)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
