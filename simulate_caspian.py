"""
Step 2 - Time-resolved longshore current and sediment transport.

The model calculates wave-driven quantities at each valid paired ERA5
wave observation. Annual-equivalent transport is a rate extrapolation
from the available sample, NOT an observed annual sediment volume.

Limitations:
- Only available timestamps are used; missing months are not imputed.
- Hb is a simplified offshore-wave proxy, not a transformed breaker height.
- C_VEL depends on an assumed/measured beach slope.
- CERC transport is an unvalidated screening estimate.
"""

import numpy as np
import pandas as pd
import xarray as xr

from caspian_config import (
    BEACH_SLOPE, C_VEL, DB_ASSUMED, G, GAMMA, K_CERC,
    POROSITY, RHO, RHO_S, SIM_CSV, STATIONS,
    SUMMARY_CSV, WAVE_FILE, haversine_km
)

REQUIRED = [
    "Station", "Wave_Lat", "Wave_Lon",
    "Mean_Hs_m", "Mean_Wave_Dir_deg",
    "Mean_Wind_ms", "Max_Wind_ms"
]

if not SUMMARY_CSV.exists():
    raise FileNotFoundError(f"{SUMMARY_CSV} not found. Run run_caspian.py first.")

df = pd.read_csv(SUMMARY_CSV)
missing = [c for c in REQUIRED if c not in df.columns]
if missing:
    raise KeyError(f"Summary CSV missing columns: {missing}")

if not WAVE_FILE.exists():
    raise FileNotFoundError(WAVE_FILE)

c_vel = 20.7 * BEACH_SLOPE if BEACH_SLOPE is not None else C_VEL

# CERC coefficient, consistent with the configured simplified formulation.
coeff = (
    K_CERC * RHO * np.sqrt(G)
    / (16.0 * np.sqrt(GAMMA) * (RHO_S - RHO) * (1.0 - POROSITY))
)

SEC_PER_YEAR = 365.25 * 24.0 * 3600.0

def wrap_angle(deg):
    return (np.asarray(deg, dtype=float) + 180.0) % 360.0 - 180.0

def circular_mean_deg(deg):
    a = np.asarray(deg, dtype=float)
    a = a[np.isfinite(a)]
    if not a.size:
        return np.nan
    r = np.deg2rad(a)
    return float(np.rad2deg(np.arctan2(np.mean(np.sin(r)),
                                       np.mean(np.cos(r)))) % 360.0)

ds = xr.open_dataset(WAVE_FILE, engine="h5netcdf")
results = []

try:
    for _, row in df.iterrows():
        name = row["Station"]

        if name not in STATIONS:
            raise KeyError(f"Unknown station in configuration: {name}")

        cfg = STATIONS[name]
        wave_lat = row["Wave_Lat"]
        wave_lon = row["Wave_Lon"]

        base = {
            "Station": name,
            "Status": "OK",
            "Mean_Wind_ms": row["Mean_Wind_ms"],
            "Max_Wind_ms": row["Max_Wind_ms"],
            "Hb_est_m": np.nan,
            "Alpha_deg": np.nan,
            "Longshore_Vel_ms": np.nan,
            "Mean_Abs_Longshore_Vel_ms": np.nan,
            "P95_Abs_Longshore_Vel_ms": np.nan,
            "Sediment_Q_m3_yr": np.nan,
            "Sediment_Q_MeanInput_m3_yr": np.nan,
            "Wave_Valid_Count": 0,
            "Wave_Valid_Fraction": np.nan,
            "Landward_Wave_Pct": np.nan,
            "Positive_Vel_Pct": np.nan,
            "Negative_Vel_Pct": np.nan,
            "lat": cfg["lat"],
            "lon": cfg["lon"],
            "Wave_Lat": wave_lat,
            "Wave_Lon": wave_lon,
            "Wave_Shift_km": np.nan,
        }

        if pd.notna(wave_lat) and pd.notna(wave_lon):
            base["Wave_Shift_km"] = round(
                float(haversine_km(cfg["lat"], cfg["lon"],
                                   wave_lat, wave_lon)), 1
            )

        if pd.isna(wave_lat) or pd.isna(wave_lon):
            base["Status"] = "No Wave Data (NaN)"
            results.append(base)
            continue

        cell = ds.sel(latitude=float(wave_lat), longitude=float(wave_lon))

        hs = np.asarray(cell["swh"].values, dtype=float).reshape(-1)
        mwd = np.asarray(cell["mwd"].values, dtype=float).reshape(-1)

        paired = np.isfinite(hs) & np.isfinite(mwd)
        hs = hs[paired]
        mwd = mwd[paired]

        total_records = int(np.asarray(cell["swh"].values).size)
        n = len(hs)

        base["Wave_Valid_Count"] = n
        base["Wave_Valid_Fraction"] = round(n / total_records, 4) if total_records else np.nan

        if n == 0:
            base["Status"] = "No Valid Paired Wave Data"
            results.append(base)
            continue

        # Time-resolved simplified wave/current calculation
        alpha = wrap_angle(mwd - cfg["shore_normal_deg"])
        hb = np.minimum(hs, GAMMA * DB_ASSUMED)

        landward = np.abs(alpha) >= 90.0

        vl = c_vel * np.sqrt(G * hb) * np.sin(2.0 * np.deg2rad(alpha))
        q = coeff * hb**2.5 * np.sin(2.0 * np.deg2rad(alpha))

        # Existing model assumption: no wave-driven longshore drift
        # when the mean wave direction is classified as landward.
        vl[landward] = 0.0
        q[landward] = 0.0

        q_annual_equivalent = q * SEC_PER_YEAR

        signed_mean_v = float(np.mean(vl))
        mean_abs_v = float(np.mean(np.abs(vl)))
        p95_abs_v = float(np.percentile(np.abs(vl), 95))

        # Legacy method retained for reproducibility/comparison.
        mean_hs = float(row["Mean_Hs_m"])
        mean_dir = float(row["Mean_Wave_Dir_deg"])

        if np.isfinite(mean_hs) and np.isfinite(mean_dir):
            legacy_hb = min(mean_hs, GAMMA * DB_ASSUMED)
            legacy_alpha = float(wrap_angle(
                mean_dir - cfg["shore_normal_deg"]
            ))

            if abs(legacy_alpha) >= 90.0:
                legacy_q = 0.0
            else:
                legacy_q = (
                    coeff * legacy_hb**2.5
                    * np.sin(2.0 * np.deg2rad(legacy_alpha))
                    * SEC_PER_YEAR
                )
        else:
            legacy_q = np.nan

        base.update({
            "Hb_est_m": round(float(np.mean(hb)), 3),
            "Alpha_deg": round(float(wrap_angle(
                circular_mean_deg(mwd) - cfg["shore_normal_deg"]
            )), 1),
            "Longshore_Vel_ms": round(signed_mean_v, 5),
            "Mean_Abs_Longshore_Vel_ms": round(mean_abs_v, 5),
            "P95_Abs_Longshore_Vel_ms": round(p95_abs_v, 5),
            "Sediment_Q_m3_yr": round(float(np.mean(q_annual_equivalent)), 1),
            "Sediment_Q_MeanInput_m3_yr": round(float(legacy_q), 1)
                if np.isfinite(legacy_q) else np.nan,
            "Landward_Wave_Pct": round(float(np.mean(landward) * 100), 2),
            "Positive_Vel_Pct": round(float(np.mean(vl > 0) * 100), 2),
            "Negative_Vel_Pct": round(float(np.mean(vl < 0) * 100), 2),
        })

        results.append(base)

finally:
    ds.close()

res_df = pd.DataFrame(results)

print("\\n=== TIME-RESOLVED LONGSHORE SIMULATION ===")
print(res_df.to_string(index=False))

res_df.to_csv(SIM_CSV, index=False)
print(f"\\nSaved: {SIM_CSV}")
print("\\nIMPORTANT: Sediment_Q_m3_yr is a sampled-period annual-equivalent rate,")
print("not a measured annual sediment volume or a full-year climatology.")
