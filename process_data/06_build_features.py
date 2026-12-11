"""Add the features for modelling and evaluation to the joined forecast table.

Input:    data/prepared/forecasts_vs_dwd.csv (written by notebook 06)
Output:   data/prepared/features.csv
Run:      uv run ./process_data/06_build_features.py

The choices behind each feature (thresholds etc.) are explained in CLAUDE.md.
"""

import pandas as pd

from common import DATA_DIR

WET_MM = 0.1  # smallest rain amount DWD can measure
EXTREME_TEMP_SHARE = 0.05  # warmest / coldest 5 % of hours
HEAVY_RAIN_SHARE = 0.10  # wettest 10 % of wet windows

df = pd.read_csv(DATA_DIR / "prepared" / "forecasts_vs_dwd.csv", parse_dates=["init_time", "valid_time"])

# Keep only days on which all four models have a run (fair comparison)
models_per_day = df.groupby("init_time")["model"].nunique()
common_days = models_per_day[models_per_day == 4].index
df = df[df["init_time"].isin(common_days)]

# Drop rows without forecast or measurement (about 1 %)
df = df.dropna(subset=["t2m", "precip", "obs_t2m", "obs_precip"])

# 1. Signed error: negative means the model was too cold
df["err_t2m"] = df["t2m"] - df["obs_t2m"]

# 2. Model family
families = {"AIFS": "AI", "GraphCast": "AI", "IFS": "physics", "GFS": "physics"}
df["family"] = df["model"].map(families)

# 3. Time of day of the forecast hour (0, 6, 12 or 18 UTC)
df["hour"] = df["valid_time"].dt.hour

# 4. Season of the forecast hour
seasons = {
    12: "winter", 1: "winter", 2: "winter",
    3: "spring", 4: "spring", 5: "spring",
    6: "summer", 7: "summer", 8: "summer",
    9: "autumn", 10: "autumn", 11: "autumn",
}
df["season"] = df["valid_time"].dt.month.map(seasons)

# 5. Wet flags: at least 0.1 mm in the 6 h window
df["forecast_wet"] = df["precip"] >= WET_MM
df["obs_wet"] = df["obs_precip"] >= WET_MM

# 6. Extreme flags, based on the measurement.
# Thresholds are computed with every measured hour counted once.
obs = df.drop_duplicates("valid_time")[["valid_time", "obs_t2m", "obs_precip"]].copy()
obs["month"] = obs["valid_time"].dt.month
obs["hour"] = obs["valid_time"].dt.hour

# Typical temperature for each month and time of day
obs["typical_t2m"] = obs.groupby(["month", "hour"])["obs_t2m"].transform("mean")
obs["obs_t2m_anom"] = obs["obs_t2m"] - obs["typical_t2m"]  # deviation from typical

hot_limit = obs["obs_t2m_anom"].quantile(1 - EXTREME_TEMP_SHARE)
cold_limit = obs["obs_t2m_anom"].quantile(EXTREME_TEMP_SHARE)
wet_hours = obs[obs["obs_precip"] >= WET_MM]
heavy_rain_limit = wet_hours["obs_precip"].quantile(1 - HEAVY_RAIN_SHARE)

df = df.merge(obs[["valid_time", "obs_t2m_anom"]], on="valid_time")  # add deviation to every row
df["obs_hot"] = df["obs_t2m_anom"] >= hot_limit
df["obs_cold"] = df["obs_t2m_anom"] <= cold_limit
df["obs_heavy_rain"] = df["obs_precip"] >= heavy_rain_limit

# Put the columns in a readable order
columns = [
    "model", "family", "init_time", "lead_time_h", "valid_time", "hour", "season",
    "t2m", "obs_t2m", "err_t2m", "abs_err_t2m", "obs_t2m_anom", "obs_hot", "obs_cold",
    "precip", "obs_precip", "forecast_wet", "obs_wet", "obs_heavy_rain",
]
df = df[columns]

out_csv = DATA_DIR / "prepared" / "features.csv"
df.to_csv(out_csv, index=False)

print(f"Common days: {len(common_days)}, rows: {len(df)}")
print(f"Hot:   at least {hot_limit:+.1f} °C above typical ({(obs['obs_t2m_anom'] >= hot_limit).sum()} hours)")
print(f"Cold:  at least {-cold_limit:.1f} °C below typical ({(obs['obs_t2m_anom'] <= cold_limit).sum()} hours)")
print(f"Heavy rain: at least {heavy_rain_limit:.1f} mm in 6 h ({(wet_hours['obs_precip'] >= heavy_rain_limit).sum()} windows)")
print(f"Saved: {out_csv}")
