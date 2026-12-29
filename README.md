# Earth Vital Signs

**A daily check-up of the planet.** Air and ocean temperature, polar sea ice, CO₂ and El Niño, collected every day from NOAA, NSIDC and Copernicus, checked, and turned into charts and free data anyone can use.

<p align="center"><img src="https://raw.githubusercontent.com/yasumorishima/earth-vital-signs/charts/today.png" alt="Today's air temperature, ocean temperature, Arctic and Antarctic sea ice, CO2 and El Niño, each ranked against the same day in earlier years" width="100%"></p>

<p align="center"><sub>Every picture on this page is redrawn automatically after each daily update. "Highest for 1 Dec in 87 years" means that, of the 87 years with a value for 1 December, none was warmer. In the first weeks of January, the pictures that follow "this year" still show last year.</sub></p>

---

## The story in five pictures

### 1. The planet keeps getting warmer

<p align="center"><img src="https://raw.githubusercontent.com/yasumorishima/earth-vital-signs/charts/spiral.gif" alt="Monthly global temperature since 1940 wound into a spiral that grows outward year by year" width="420"></p>

Each loop is one year, January at the top, going round like a clock. The further out the line, the warmer that month was compared with 1850-1900, before industry took off. The early years (dark blue) stay near the middle; recent years (yellow) push past the dashed **+1.5 °C** circle and touch **+2.0 °C**. A single month above 1.5 °C is not the Paris Agreement limit, which is about warming averaged over some 20 years, but the direction is clear.

The same temperatures in 3D, week by week:

<p align="center"><a href="https://yasumorishima.github.io/earth-vital-signs/tower.html"><img src="https://raw.githubusercontent.com/yasumorishima/earth-vital-signs/charts/tower.gif" alt="A turning 3D tower of weekly global temperature since 1940, one ring per year, narrow and blue at the bottom, wide and red at the top" width="420"></a><br><b><a href="https://yasumorishima.github.io/earth-vital-signs/tower.html">▶ Turn the tower yourself</a></b></p>

Each ring is again one year, now stacked with 1940 at the bottom and this year on top. The wider and redder the ring, the warmer the week. The black line is this year so far, with a gap for the weeks still to come; the dashed ring is **+1.5 °C**. The page you can turn opens in Japanese; press **English** at its top right to switch.

### 2. Where the ocean is warmer than normal

<p align="center"><a href="https://yasumorishima.github.io/earth-vital-signs/globe.html"><img src="https://raw.githubusercontent.com/yasumorishima/earth-vital-signs/charts/globe.gif" alt="A turning globe showing where the sea surface is warmer (red) or colder (blue) than the 1991-2020 normal for the date" width="460"></a><br><b><a href="https://yasumorishima.github.io/earth-vital-signs/globe.html">▶ Turn the globe yourself</a></b></p>

The latest week of ocean surface temperature, compared with the 1991-2020 average for the same time of year. Red water is warmer than normal, blue is colder. The box marks the stretch of the Pacific that forecasters watch for El Niño: during an El Niño it turns red, during its opposite, La Niña, blue. The newest two to three weeks can still be revised. The page you can turn opens in Japanese; press **English** at its top right to switch.

### 3. Will this year be the hottest ever measured?

<p align="center"><img src="https://raw.githubusercontent.com/yasumorishima/earth-vital-signs/charts/race.gif" alt="This year's average temperature so far, racing the warmest year on record week by week" width="640"></p>

The red line is this year's average temperature so far; the black line is the record year at the same point. Wherever red is above black, this year is ahead. During most of January the chart still shows the year before.

### 4. Polar sea ice is running low

<p align="center"><img src="https://raw.githubusercontent.com/yasumorishima/earth-vital-signs/charts/sea_ice_year.gif" alt="This year's Arctic and Antarctic sea ice drawn week by week over every year since 1979" width="100%"></p>

Each grey line is one year since 1979. Sea ice grows in winter and melts in summer, so the lines rise and fall. The red line is this year: the lower it runs, the less ice there is than usual for that date. In January, before there is enough of the new year to draw, the chart still shows the year before.

### 5. The cause: CO₂ keeps climbing

<p align="center"><img src="https://raw.githubusercontent.com/yasumorishima/earth-vital-signs/charts/co2.png" alt="Daily CO2 measured at Mauna Loa, Hawaii, since 1974, rising every year" width="100%"></p>

Carbon dioxide measured on Mauna Loa, Hawaii. Before industry it was about 280 ppm (parts per million). The yearly wiggle is plants breathing in and out with the seasons; the climb underneath is mostly from burning coal, oil and gas. CO₂ traps heat, which is why the pictures above move the way they do.

<details>
<summary><b>More charts: every day of every year for air and ocean temperature, and both poles</b></summary>

Every grey line is one complete year; the red line is this year and the black one the record year.

![Daily global air temperature above 1850-1900 for every year since 1940](https://raw.githubusercontent.com/yasumorishima/earth-vital-signs/charts/air_temperature.png)

![Daily sea surface temperature 60S-60N for every year since 1982](https://raw.githubusercontent.com/yasumorishima/earth-vital-signs/charts/sst.png)

![Arctic and Antarctic sea ice extent for every year since 1979](https://raw.githubusercontent.com/yasumorishima/earth-vital-signs/charts/sea_ice.png)

</details>

---

## How it works

Every day, without anyone pressing a button:

```mermaid
flowchart LR
    A["🛰️ Satellites and stations<br/>NOAA · NSIDC · Copernicus"] --> B["🤖 Daily robot<br/>downloads the newest numbers"]
    B --> C(["✅ Checks<br/>complete? plausible?<br/>matches the official figures?"])
    C -- all pass --> D["📊 Updated data and charts<br/>this page · Kaggle"]
    C -- any fails --> E["🛑 Nothing changes<br/>yesterday's data stays"]
```

The checks matter: if a source sends a broken file, the update stops instead of publishing wrong numbers. If the ocean temperature source is down, its last good numbers stay and everything else is still updated. [How each update is checked](#how-each-update-is-checked) lists them.

## Explore it yourself, no installation needed

The data is published on Kaggle as [**Earth Vital Signs - Daily Climate Indicators**](https://www.kaggle.com/datasets/yasunorim/earth-vital-signs-daily). These notebooks open in your browser, with charts and short explanations. Each shows the data as of its last run on Kaggle; Copy & Edit and run it to see the latest numbers:

| Notebook | The question it answers |
|---|---|
| [Climate in 3D: towers you can turn](https://www.kaggle.com/code/yasunorim/climate-in-3d-towers-you-can-turn) | What do 87 years of warming, polar sea ice and El Niño look like as shapes you can turn? ([source](notebooks/climate-3d/climate-3d.ipynb)) |
| [El Nino 2026: how strong, and how much warmer?](https://www.kaggle.com/code/yasunorim/el-nino-2026-how-strong-and-how-much-warmer) | How does the current El Niño compare with every one since 1950, and how much of the recent heat is El Niño? ([source](notebooks/el-nino/el-nino.ipynb)) |
| [Will this year be the warmest?](https://www.kaggle.com/code/yasunorim/earth-vital-signs-will-this-year-be-the-warmest) | Is this year on course for a record, and how many days went above 1.5 °C? ([source](notebooks/hottest-year/hottest-year.ipynb)) |
| [Is today a climate record?](https://www.kaggle.com/code/yasunorim/earth-vital-signs-is-today-a-climate-record) | Where does the latest day rank against the same date in every earlier year? ([source](notebooks/todays-records/todays-records.ipynb)) |
| [A first look](https://www.kaggle.com/code/yasunorim/earth-vital-signs-a-first-look) | A guided tour of every file, starting with the temperature spiral ([source](notebooks/earth-vital-signs-starter.ipynb)) |

You can also download the CSV files below and open them in Excel or Google Sheets.

---

## For data users

### Files

| File | What | From |
|---|---|---|
| [`data/sea_ice_extent_daily.csv`](data/sea_ice_extent_daily.csv) | Arctic, Antarctic and global sea ice extent, with anomaly, rank for the date, record-low flag, year-over-year change | 1978-10-26 |
| [`data/co2_daily_mauna_loa.csv`](data/co2_daily_mauna_loa.csv) | Daily CO2 at Mauna Loa, with year-over-year change and record-high flag | 1974-05 |
| [`data/greenhouse_gases_monthly.csv`](data/greenhouse_gases_monthly.csv) | Monthly CO2 (Mauna Loa, global), CH4, N2O, SF6, with annual growth | 1958 / 1979+ |
| [`data/sst_daily.csv`](data/sst_daily.csv) | Daily sea surface temperature for 11 regions (incl. Niño 1+2, 3, 3.4, 4 and the Indian Ocean Dipole poles), 1991-2020 anomalies, records, DMI, relative Niño 3.4 | 1981-09-01 |
| [`data/air_temperature_daily.csv`](data/air_temperature_daily.csv) | Daily global 2 m air temperature (ERA5, via Copernicus Climate Pulse) with the 1991-2020 anomaly, rank for the date and record flag, the anomaly above 1850-1900 as C3S computes it, days above 1.5 / 2.0 C, a 365-day mean, and the year-to-date mean with its rank | 1940-01-01 |
| [`data/enso_monthly.csv`](data/enso_monthly.csv) | Oceanic Niño Index (ONI) and Relative ONI (RONI) from NOAA CPC, with El Niño / La Niña episodes by CPC's rule | 1950 |
| [`data/atmosphere_indices_daily.csv`](data/atmosphere_indices_daily.csv) | Daily AO, NAO, PNA and AAO from NOAA CPC | 1950-01-01 |
| [`data/climate_drivers_monthly.csv`](data/climate_drivers_monthly.csv) | Greenhouse gas effective radiative forcing (CO2, CH4, N2O; NOAA AGGI expressions), total solar irradiance (NOAA CDR), PDO (NOAA NCEI) | 1854-01 |
| [`data/climate_monthly_panel.csv`](data/climate_monthly_panel.csv) | Everything above as monthly columns, one row per month | 1950-01 |

Column-by-column descriptions are in [`kaggle/settings.json`](kaggle/settings.json) (generated with the Kaggle metadata by `scripts/make_kaggle_meta.py`, which fails if a description and the data disagree). The latest dates are in [`data/summary.json`](data/summary.json). The charts are drawn by [`scripts/make_charts.py`](scripts/make_charts.py) (the globe by [`scripts/globe.py`](scripts/globe.py)) and pushed to the [`charts`](../../tree/charts) branch, replacing the previous set. The [globe](https://yasumorishima.github.io/earth-vital-signs/globe.html) and [tower](https://yasumorishima.github.io/earth-vital-signs/tower.html) you can turn are in [`web/`](web) and get the same data after each update.

The El Niño strength on the check-up card uses the customary ONI bands (weak 0.5, moderate 1.0, strong 1.5, very strong 2.0 °C); NOAA CPC's official episode rule is in `enso_monthly.csv`.

### Why another copy

The most-used Kaggle copies of these series stopped updating in 2017-2019. This one is regenerated daily, adds what the sources do not publish (daily Niño-box and regional SST, ranks and records for each calendar day, a monthly panel of all indicators), and only changes after checks pass.

Ranks and record flags compare a value with the same calendar day of its own year and earlier years only, so later years never change an earlier day (a recent day can still move while the source may revise its value), and the columns can be used as targets without look-ahead.

### How each update is checked

`scripts/build.py` fetches every source, then runs gates before writing anything. One failure stops the whole update and leaves `data/` as it was.

<details>
<summary>All checks</summary>

- Dates are unique; the daily SST and air temperature series have no missing days and every region is defined every day.
- Values are inside a plausible physical range.
- The latest date is recent, so a source that silently stopped is flagged (as a warning, recorded in `summary.json` under `stale_sources`).
- The ocean temperature file is taken from a second NOAA PSL server when the first is down. If neither answers, the published table is kept with a warning while the other tables are updated; once it is more than 14 days old, the update stops. Warnings and failed updates open an [issue](../../issues?q=label%3Asource-alert), which closes when an update runs clean.
- Every row already published that is older than the revision window is still present and unchanged, in every published column. New columns may be added; none may be dropped. Sources revise recent values (preliminary SST for about two to three weeks, CO2 after calibration), so only older rows are frozen. NOAA GML says its greenhouse gas values may be revised slightly after quality control, so in that table each update may move an older value by at most 0.2 ppm (CO2), 0.5 ppb (CH4), 0.05 ppb (N2O) or 0.03 ppt (SF6). If a source reprocesses its history beyond that, the update stops for a human to look. NOAA CPC re-normalizes its indices, so for those tables only the rows are guaranteed.
- SST means are computed here from the full 0.25-degree OISST v2.1 grid (cos-latitude weights, ocean cells only). Each run recomputes one finalized day from NCEI's separate per-day file and requires the same means for all 11 regions to within 0.005 C, compares the 7-day means of the four Niño boxes with NOAA CPC's weekly Niño SST over the last year, and compares the 60S-60N anomaly with ERA5's independent SST (Copernicus Climate Pulse).
- The derived columns are checked against what their publishers print. The anomaly above 1850-1900 uses C3S's day-of-year offset (0.88 + 0.05 sin + 0.07 cos, 0.79-0.97 C); its yearly means must reproduce C3S's published 1.48 C (2023), 1.60 C (2024) and 1.47 C (2025), and the offset's peak and dip must fall in the months C3S states. The El Niño / La Niña episodes must match the colours of CPC's own ONI and RONI tables (a difference is allowed only at a value of exactly +-0.45, which CPC rounds from more digits than it publishes, or where a run is still open). The annual means of the greenhouse gas forcing must reproduce NOAA's AGGI table within 0.004 W m-2. The solar irradiance years already published must come back unchanged when re-downloaded.
- `scripts/test_get.py` runs first and checks that the downloader fails closed on a 404, a server that ignores HTTP Range, and a file replaced mid-download, and resumes dropped connections to the exact bytes. `scripts/test_derived.py` checks the offset, the episode rule, the CPC table parser, the year-to-date means and the forcing expressions against values worked out by hand.
- The globe is drawn from NCEI's daily grids, and only if the regional means of all 7 days match `sst_daily.csv` to within 0.005 C; otherwise the previous globe stays. `scripts/test_globe.py` checks this before each drawing.

</details>

## Sources and citation

Please cite the producers, not this repository.

- **Sea ice**: Fetterer, F., Knowles, K., Meier, W. N., Savoie, M., Windnagel, A. K. & Stafford, T. (2025). *Sea Ice Index* (G02135, Version 4). Boulder, Colorado USA. NSIDC: National Snow and Ice Data Center. https://doi.org/10.7265/a98x-0f50
- **Mauna Loa CO2**: Dr. Xin Lan, NOAA/GML (gml.noaa.gov/ccgg/trends/) and Dr. Ralph Keeling, Scripps Institution of Oceanography (scrippsco2.ucsd.edu/).
- **Global greenhouse gases**: Lan, X., Tans, P. and K.W. Thoning: Trends in globally-averaged CO2 determined from NOAA Global Monitoring Laboratory measurements. https://doi.org/10.15138/9N0H-ZH07, and the CH4, N2O and SF6 pages at https://gml.noaa.gov/ccgg/trends/
- **Sea surface temperature**: NOAA OISST v2.1 (Huang, B. et al. 2021, *J. Climate*, doi:10.1175/JCLI-D-20-0166.1). Data provided by the NOAA PSL, Boulder, Colorado, USA, from their website at https://psl.noaa.gov
- **Air temperature**: ERA5 daily global mean 2 m temperature from Copernicus Climate Pulse (https://pulse.climate.copernicus.eu). Contains modified Copernicus Climate Change Service information [year of the data]. Neither the European Commission nor ECMWF is responsible for any use that may be made of the Copernicus information or data it contains. ERA5: Hersbach, H. et al. (2020), *Q. J. R. Meteorol. Soc.*, 146, 1999-2049, doi:10.1002/qj.3803. Copernicus data are free and open, with attribution as above. NCEP/NCAR Reanalysis 1 was considered but stopped on 2026-03-17.
- **ENSO and circulation indices**: NOAA Climate Prediction Center (https://www.cpc.ncep.noaa.gov). Indian Ocean Dipole definition: Saji, N. H. et al. (1999), *Nature* 401, 360-363. AMO definition: Trenberth, K. E. & Shea, D. J. (2006), *Geophys. Res. Lett.* 33, L12704. CPC's `oni.ascii.txt` now serves the ERSST v6 ONI.
- **Pre-industrial offset**: Copernicus Climate Change Service, Climate Bulletin, "About the data and analysis" (https://climate.copernicus.eu/climate-bulletin-about-data-and-analysis).
- **Greenhouse gas forcing**: expressions of NOAA's Annual Greenhouse Gas Index (https://gml.noaa.gov/aggi/; Forster et al. 2021, Smith et al. 2021).
- **Total solar irradiance**: Coddington, O., Lean, J., Lindholm, C., the NASA Solar Irradiance Science Team Program and the NOAA CDR Program (2024): NOAA Climate Data Record (CDR) of Total Solar Irradiance (TSI), Version 3.0. NOAA NCEI. https://doi.org/10.25921/k2ff-p712
- **PDO**: NOAA National Centers for Environmental Information (https://www.ncei.noaa.gov/access/monitoring/pdo/).

## License

The source values are redistributed under each provider's terms, which make them freely available and ask for the attribution above. The code and the derived regional means, anomalies and ranks are MIT-licensed. This project is not affiliated with NOAA, NSIDC, NCEP, ECMWF or Copernicus.
