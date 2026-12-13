# CLAUDE.md

Guide for LLM assistants working in this repository.

> **Keep this file up to date.** Whenever you change the codebase (new, renamed or deleted files, changed
> columns or units, new design decisions, finished or new next steps), update this file in the same change.
> If the change affects what users can do, update `README.md` too. Never leave this file describing an old state.

## Project in one paragraph

Student project for the course Data Analytics (M-Inf, HAW Hamburg, WiSe 2026/27, team of two). We compare **AI weather
models** (AIFS Single, GraphCast) with **physics models** (IFS control run, GFS) against **DWD station measurements** at
Hamburg-Fuhlsbüttel. Question: how does each model's error grow with lead time, how do AI and physics differ, and does
that depend on season, time of day or extremes (hypothesis: AI smooths extremes more). Variables: 2 m temperature and
precipitation only. The full project idea lives in the claude.ai project "Data Analytics" (doc "Project idea").

Course milestones: 20.11.2026 data preparation + exploratory analysis, 18.12.2026 modelling + evaluation,
22.01.2027 presentation.

## Fixed design decisions

- **Single forecasts only, no ensembles**
- **Station:** DWD 01975 Hamburg-Fuhlsbüttel (53.6332 N, 9.9881 E). All models use the nearest 0.25° grid point
  (53.75 N, 10.0 E, about 13 km away).
- **Time window:** 01.04.2024 (start of AIFS Single archive) until today.
- **Start time:** 00 UTC forecasts only.
- **Lead times for the comparison:** +6 h to +240 h in 6 h steps (GraphCast reaches 10 days only).
- **Initial state:** AIFS, IFS and GraphCast (IFS start) share ECMWF's initial state. GFS uses NOAA's own, so method and
  initial state are mixed for GFS. State this in the interpretation.
- **Time-of-day trap:** with 00 UTC starts, +12 h is always midday. Compare same-time-of-day lead times (+24 h, +48 h, ...)
  or plot one curve per time of day.
- **Model versions:** AIFS changed versions (test until 25.02.2025, v1, v1.1 on 27.08.2025, v2 on 12.05.2026 together with
  IFS Cycle 50r1). Undecided: keep a version column and split the evaluation, or ignore it. A quick check showed no
  visible jump in the monthly +24 h MAE at the change dates.
- **Precipitation timing (verified by correlation, AIFS/IFS/GFS/GraphCast vs DWD):** model values and DWD `R1` both refer to the interval *before* the
  timestamp. A 6 h window ending at t = DWD hours t-5 ... t.
- **Fair comparison:** only use the init days where all four models have a run (759 days; GraphCast has gaps).

## Feature decisions (for modelling, decided 11.12.2026)

Script `process_data/06_build_features.py` adds these columns to the joined table and drops rows:

- **In total 18 % of the rows are dropped** (144,800 to 119,345).
- **17 % because of the GraphCast gaps:** days without a GraphCast run are dropped for *all four* models (fair
  comparison), leaving 759 of about 960 forecast days. GraphCast misses mostly late Aug 2024 to Jan 2025 and
  May/Jun 2026, so **winter 2024/25 is underrepresented** and winter results rest mostly on 2025/26. Name this as a
  limitation in the presentation. (Slides and notebook 06 already used the same 759 days.)
  Common days per winter (Dec-Feb): 2024/25 only 37, 2025/26 90. Per season: summer 250, spring 217,
  autumn 165, winter 127 (autumn is also thin because the gap starts in late August 2024).
- **1 % because the measurement or forecast value is missing** in that row.

Every extreme flag describes the *measured* hour, so all models and lead times forecasting that hour get the
same flag.

| Column | Meaning | Why / used later for |
| --- | --- | --- |
| `err_t2m` | forecast minus measurement in °C; negative = model too cold | The absolute error hides the direction; the mean signed error is the bias. Target of the regression (cold bias), basis for extremes and association rules |
| `family` | `AI` (AIFS, GraphCast) or `physics` (IFS, GFS) | Research question 3 compares the families; input for regression and association rules |
| `hour` | hour of `valid_time`: 0, 6, 12 or 18 UTC | Separates time of day from lead time (with 00 UTC starts both are linked); cold bias question |
| `season` | from the month of `valid_time` (Dec-Feb winter, ...) | Which season is hardest. `valid_time`, not `init_time`, because a +240 h forecast can be valid in the next season |
| `forecast_wet`, `obs_wet` | at least 0.1 mm in the 6 h window | 0.1 mm is the smallest amount DWD measures and the usual "precipitation day" limit; without it tiny model values (0.05 mm) would count as rain. Basis for rain as classification (precision, recall, F1) |
| `obs_t2m_anom` | measured temperature minus the typical value for that month and time of day (mean over our period) | Basis for the temperature extreme flags |
| `obs_hot`, `obs_cold` | `obs_t2m_anom` in the top / bottom 5 %: at least +6.3 °C above or 5.5 °C below typical (about 158 hours each) | Do models smooth extremes? |
| `obs_heavy_rain` | wettest 10 % of the wet windows: at least 5.4 mm per 6 h (72 windows) | Heavy rain underestimated? |

How the thresholds were chosen (one-off check on 11.12.2026, not in a notebook). Criteria: enough *independent*
events (flagged hours at most 24 h apart count as one event), no mixing with season or time of day, and a stable
result (95 % bootstrap range over events for the difference AIFS minus IFS).

- **Reference for temperature extremes:** compared with the whole data, 90 % of "hot" hours were summer and 88 % of
  "cold" hours winter (extreme = season). Compared per month, 62 % of hot hours were 12 UTC and 60 % of cold hours
  00 UTC (extreme = time of day, which mixes with the cold bias). Compared per month *and* time of day, flags spread
  over all seasons and hours (still fewer hot flags at 06 UTC, 2 %, than at 12 UTC, 7 %).
- **5 % for temperature:** about 48 events per side. From 1 % to 5 % the bootstrap range for AIFS minus IFS shrinks
  strongly (width 1.6 to 0.3 °C, lead 1-3 days), after 5 % hardly at all, while the flagged hours become clearly less
  extreme (mean deviation +8.2 °C at 5 %, +5.4 °C at 20 %). The model ranking is the same for 2 % to 20 %.
- **10 % for heavy rain:** 5 % gives only 37 windows (31 events) and the model ranges overlap completely; 10 % gives
  72 windows (52 events), similar to the temperature extremes. The DWD warning level for heavy rain (20 mm in 6 h)
  was reached only 6 times, too rare to use. Even at 10 % the models cannot be clearly separated on heavy rain; all
  of them forecast only about 20 to 40 % of the heavy-rain amount (lead 1-3 days).
- **Selection effect (for interpretation):** because extremes are picked from the measurement, every imperfect
  forecast looks smoothed (too cold on hot hours, too warm on cold ones). Only differences between models are
  meaningful. First hint: on hot hours IFS is more too cold than AIFS (against our hypothesis); on cold hours AIFS
  and IFS do not differ.

## Current state

Full downloads are done (forecasts 01.04.2024 to 17./18.11.2026). The team copied all CSVs by hand into
`data/full_datasets/`, which is what the notebooks read; there the DWD precipitation file is named
`dwd_01975_rainfall_hourly.csv` (script 01 writes `..._precipitation_hourly.csv`).

Exploratory analysis is done in `explore_data/` (notebooks are in German, executed with outputs):
notebooks 01 to 05 look at each source alone (completeness, missing values, ranges, distributions, precipitation
units, findings at the end); notebook 06 is deliberately short: it unifies all models, joins them with DWD, shows per model a scatter
(day 2) and the temperature MAE by lead time, and compares all models on common days (MAE, share of wet windows).
Keep it short; the team wants only the essentials there. Notebook 06 writes the tidy table `data/prepared/forecasts_vs_dwd.csv`.

Modelling has started: `process_data/06_build_features.py` turns that table into `data/prepared/features.csv`
(common days only, plus the features described above). Modelling notebooks live in `model_data/` (German, like
`explore_data/`, executed with outputs, read `data/prepared/features.csv`).

Rain as classification (`model_data/01_rain_classification.ipynb`, all lead times together): F1 is almost equal for
all models (0.51 to 0.52). AI has high recall (AIFS 0.84, GraphCast 0.80) and low precision (0.38, 0.39), physics
the other way round (IFS 0.64 / 0.43, GFS 0.62 / 0.44). Accuracy misleads: "never rain" reaches 0.77. F1 falls from
about 0.7 (day 1) to about 0.3 (day 10); from about day 8 the physics models fall below the "always rain" baseline
(F1 0.37), AI stays around it; precision of all models drops to the wet share (23 %) by day 10.

Main findings so far (common days): AIFS and GraphCast have the lowest temperature MAE at all lead times (about
0.9 °C at +24 h, 2.8 to 3.0 °C at +240 h), IFS is 0.1 to 0.4 °C worse, GFS worst. All models are too cold, most at
18 UTC. AI models predict light rain far too often (wet 6 h windows: AIFS 50 %, GraphCast 47 %, IFS 34 %, GFS 32 %,
DWD 23 %). A quick check (not in the notebooks) showed no clear sign that AI smooths temperature extremes, and
heavy rain is underestimated by all models.

## Codebase

Download code is in `process_data/`, exploration notebooks in `explore_data/`, modelling notebooks in `model_data/`. Scripts run with `uv run ./process_data/<script>.py`. Scripts 02 to 05 also accept `--limit N` (first N forecasts); script 01 (DWD) has no `--limit` and always saves the full window.

| File                            | Purpose                                                                                                                                                         |
| ------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `common.py`                     | Settings (`STATION_ID`, `STATION_LAT/LON`, `START`, `END`, `VARIABLES`, `DATA_DIR`), `parse_limit`, and `download_dynamical_point()` used by scripts 02, 04, 05 |
| `01_download_dwd_data.py`       | Downloads DWD zips (`historical` and `recent`), merges them, writes two hourly CSVs                                                                             |
| `02_download_aifs_data.py`      | AIFS Single via dynamical.org                                                                                                                                   |
| `03_download_graphcast_data.py` | GraphCast from public S3 bucket `noaa-oar-mlwp-data`, parallel (`--workers`, default 4)                                                                         |
| `04_download_ifs_data.py`       | IFS ensemble member 0 (control run) via dynamical.org                                                                                                           |
| `05_download_gfs_data.py`       | GFS via dynamical.org                                                                                                                                           |
| `06_build_features.py`          | Reads `prepared/forecasts_vs_dwd.csv`, keeps common days, adds features, writes `prepared/features.csv` (needs notebook 06 run first) |

| Notebook (`explore_data/`)      | Purpose                                                                                       |
| ------------------------------- | --------------------------------------------------------------------------------------------- |
| `01_first_look_dwd.ipynb`       | DWD temperature, humidity, precipitation, quality levels                                      |
| `02_first_look_aifs.ipynb`      | AIFS completeness, temperature, precipitation in mm per 6 h                                   |
| `03_first_look_graphcast.ipynb` | GraphCast gaps per month, fill-value cleaning, Kelvin/metre conversion, negative precip       |
| `04_first_look_ifs.ipynb`       | IFS completeness, step change at +144 h, precipitation per 6 h window                         |
| `05_first_look_gfs.ipynb`       | GFS completeness, step change at +120 h, 43 °C outlier at +255 h, precipitation per 6 h window |
| `06_compare_dwd_vs_models.ipynb`| Unify and join, DWD vs each model (scatter + MAE), all models on common days, short findings  |

| Notebook (`model_data/`)        | Purpose                                                                                       |
| ------------------------------- | --------------------------------------------------------------------------------------------- |
| `01_rain_classification.ipynb`  | Rain yes/no per 6 h window as classification: TP/FP/FN/TN, accuracy, precision, recall, F1 per model, baselines "never/always rain", scores by lead time. Counted with pandas, no scikit-learn |

How the downloads work:

- **dynamical.org scripts** open the lazy dataset with `dynamical_catalog.open(name, chunks=None)`, pick the 00 UTC start
  times in the window, select the nearest grid point and download in batches of 20 start times, appending to the CSV.
  Start times already in the CSV are skipped, so interrupted runs resume.
- **GraphCast** reads one NetCDF file per day directly from S3 (`GRAP_v200_IFS` first, then `GRAP_v100_IFS`), only the
  station grid point. Days without a file are listed in `data/graphcast/graphcast_missing_inits.txt`. A network error skips that day (not saved, retried on the next run); a full run takes many hours, so use `--workers 12` or more.
- **DWD**: `historical` and `recent` zips are merged, `historical` wins on overlap, `-999` becomes NaN.

## Output files and their quirks

All in `data/` (git-ignored, re-created by the scripts).

| File                                             | Key columns                                                                 | Units / quirks                                                                                                                                                           |
| ------------------------------------------------ | --------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `aifs_single/aifs_single_hamburg_t2m_precip.csv` | `init_time, lead_time_h, valid_time, temperature_2m, precipitation_surface` | °C; precipitation is a **rate in kg m-2 s-1**; precipitation NaN at lead 0                                                                                               |
| `ifs/ifs_control_hamburg_t2m_precip.csv`         | same + `ensemble_member` (always 0)                                         | same units; steps are 3-hourly up to +144 h, then 6-hourly                                                                                                               |
| `gfs/gfs_hamburg_t2m_precip.csv`                 | same as AIFS                                                                | hourly up to +120 h, then 3-hourly; precipitation NaN at lead 0                                                                                                          |
| `graphcast/graphcast_ifs_hamburg_t2m_precip.csv` | `init_time, s3_prefix, time, t2, apcp`                                      | **Kelvin**; `apcp` is 6 h accumulation in **metres**; no lead-time column (`time` is the valid time); about 3500 tiny negative `apcp` values (clip to 0); NetCDF fill value 9.97e36 since 18.06.2026 at lead 0 and +6 h (set to NaN); only `GRAP_v100_IFS`; 201 of 962 days missing, mostly late Aug 2024 to Jan 2025 and May/Jun 2026 |
| `dwd/dwd_01975_air_temperature_hourly.csv`       | `time, TT_TU, RF_TU, QN_9, source`                                          | °C, relative humidity %; `time` in UTC                                                                                                                                   |
| `dwd/dwd_01975_precipitation_hourly.csv`         | `time, R1, RS_IND, WRTR, QN_8, source`                                      | `R1` is mm per hour; `time` in UTC; values from 05.09.2026 on only formally checked (`QN` = 1)                                                                          |
| `prepared/forecasts_vs_dwd.csv` (from notebook 06) | `model, init_time, lead_time_h, valid_time, t2m, precip, obs_t2m, obs_precip, abs_err_t2m` | °C and mm per 6 h; lead times +6 h to +240 h; one row per model, run and lead time; all days, not only common days                                                     |
| `prepared/features.csv` (from script 06)         | the above plus `family, hour, season, err_t2m, obs_t2m_anom, obs_hot, obs_cold, forecast_wet, obs_wet, obs_heavy_rain` | common days only, 119,345 rows; flags are True/False; see "Feature decisions" |

Also present in `data/dwd/`: the raw DWD zip files (re-downloaded automatically when missing).

## Next steps

1. Optional: move the preparation from notebook 06 into a script as well (script 06 still depends on the notebook);
   decide whether to keep the AIFS version column (so far: ignore it, name it as a limitation).
2. Modelling and evaluation (18.12.), on `features.csv`, in this order: rain as classification (done, notebook
   `model_data/01`), regression of `err_t2m` on time of day and season, extremes and outliers (model
   differences on flagged hours, faulty values like the GFS 43 °C), then clustering and association rules. Starting hypotheses: AI better on temperature; AI smears precipitation into frequent light rain;
   cold bias depends on time of day (strongest at 18 UTC); temperature extremes need a closer look.

## Working conventions

- The user is **not experienced with Python**. Write simple, readable code. Avoid clever one-liners, heavy abstraction
  and defensive code that is unlikely to fail (retries, extra validation, fallbacks "just in case").
- Comment complex lines with short comments saying what happens to the data: **never more than 10 words, ideally about 5**.
- Keep scripts short and flat. Prefer one clear step per line.
- Use `uv` (`uv sync`, `uv run`). Python 3.13, dependencies in `pyproject.toml`; add new ones there.
- Do not commit anything in `data/`. Scripts must stay resumable.
- The user is on Windows (`C:\Users\Daniel\Code\DataAnalytics`). Scripts using multiprocessing need
  `if __name__ == "__main__":`.
- When reporting to the user, be short and non-technical (project-manager level), unless asked for details.
