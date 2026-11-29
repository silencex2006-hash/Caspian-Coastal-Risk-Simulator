"""Reusable ERA5 calculation engine for arbitrary Caspian coordinates."""

import numpy as np
import xarray as xr

from caspian_config import (
    OPER_FILE, WAVE_FILE, MAX_SEARCH_KM, haversine_km,
    G, RHO, RHO_S, POROSITY, GAMMA, K_CERC,
    DB_ASSUMED, C_VEL, BEACH_SLOPE
)

def wrap_angle(deg):
    return (np.asarray(deg, dtype=float) + 180.0) % 360.0 - 180.0

def pick_cell(lat, lon, lats, lons, mask, max_km):
    LAT, LON = np.meshgrid(lats, lons, indexing="ij")
    dist = haversine_km(lat, lon, LAT, LON)
    valid_dist = np.where(mask, dist, np.inf)
    if not np.isfinite(valid_dist).any():
        return None
    i, j = np.unravel_index(np.argmin(valid_dist), dist.shape)
    if dist[i, j] > max_km:
        return None
    return i, j, float(dist[i, j])

def calculate_point(lat, lon, shore_normal_deg):
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid latitude or longitude.")
    if not (0 <= shore_normal_deg <= 360):
        raise ValueError("Shore-normal direction must be between 0 and 360 degrees.")

    with xr.open_dataset(WAVE_FILE, engine="h5netcdf") as wave, xr.open_dataset(OPER_FILE, engine="h5netcdf") as oper:
        if not np.array_equal(wave.valid_time.values, oper.valid_time.values):
            raise ValueError("Wind and wave timestamps do not match.")

        hs_all = wave["swh"]
        mwd_all = wave["mwd"]
        wind_all = np.sqrt(oper["u10"]**2 + oper["v10"]**2)

        wave_mask = (
            hs_all.notnull().any("valid_time")
            & mwd_all.notnull().any("valid_time")
        ).values
        wind_mask = wind_all.notnull().any("valid_time").values

        wc = pick_cell(
            lat, lon, wave.latitude.values, wave.longitude.values,
            wave_mask, MAX_SEARCH_KM
        )
        oc = pick_cell(
            lat, lon, oper.latitude.values, oper.longitude.values,
            wind_mask, np.inf
        )
        if wc is None:
            raise ValueError("No valid wave cell within 100 km.")
        if oc is None:
            raise ValueError("No valid wind cell is available in the wind grid.")

        wi, wj, wave_dist = wc
        oi, oj, wind_dist = oc

        hs = hs_all.isel(latitude=wi, longitude=wj).values.astype(float)
        mwd = mwd_all.isel(latitude=wi, longitude=wj).values.astype(float)
        wind = wind_all.isel(latitude=oi, longitude=oj).values.astype(float)

        paired = np.isfinite(hs) & np.isfinite(mwd)
        hs, mwd = hs[paired], mwd[paired]

        if not len(hs):
            raise ValueError("No paired valid wave observations at this point.")

        alpha = wrap_angle(mwd - shore_normal_deg)
        hb = np.minimum(hs, GAMMA * DB_ASSUMED)
        landward = np.abs(alpha) >= 90

        c_vel = 20.7 * BEACH_SLOPE if BEACH_SLOPE is not None else C_VEL
        vl = c_vel * np.sqrt(G * hb) * np.sin(2 * np.deg2rad(alpha))
        vl[landward] = 0

        coeff = (
            K_CERC * RHO * np.sqrt(G)
            / (16 * np.sqrt(GAMMA) * (RHO_S - RHO) * (1 - POROSITY))
        )
        q = coeff * hb**2.5 * np.sin(2 * np.deg2rad(alpha))
        q[landward] = 0

        seconds_per_year = 365.25 * 24 * 3600
        valid_wind = wind[np.isfinite(wind)]

        return {
            "latitude": lat,
            "longitude": lon,
            "shore_normal_deg": shore_normal_deg,
            "wave_cell_lat": float(wave.latitude.values[wi]),
            "wave_cell_lon": float(wave.longitude.values[wj]),
            "wave_distance_km": wave_dist,
            "wind_cell_lat": float(oper.latitude.values[oi]),
            "wind_cell_lon": float(oper.longitude.values[oj]),
            "wind_distance_km": wind_dist,
            "valid_wave_count": int(len(hs)),
            "valid_wave_fraction": float(len(hs) / len(paired)) if len(paired) else 0,
            "mean_hb_m": float(np.mean(hb)),
            "mean_signed_velocity_ms": float(np.mean(vl)),
            "mean_abs_velocity_ms": float(np.mean(np.abs(vl))),
            "p95_abs_velocity_ms": float(np.percentile(np.abs(vl), 95)),
            "sediment_q_annual_equivalent_m3_yr": float(np.mean(q) * seconds_per_year),
            "mean_wind_ms": float(np.mean(valid_wind)) if len(valid_wind) else np.nan,
            "max_wind_ms": float(np.max(valid_wind)) if len(valid_wind) else np.nan,
            "landward_wave_pct": float(np.mean(landward) * 100),
            "sample_start": str(wave.valid_time.values[0]),
            "sample_end": str(wave.valid_time.values[-1]),
            "time_series": {
                "time": wave.valid_time.values[paired].astype(str).tolist(),
                "wave_height_m": hs.tolist(),
                "breaker_height_m": hb.tolist(),
                "wave_angle_deg": alpha.tolist(),
                "longshore_velocity_ms": vl.tolist(),
                "wind_time": wave.valid_time.values.astype(str).tolist(),
                "wind_speed_ms": wind.tolist(),
            },
        }


def calculate_risk(result):
    """Unvalidated relative coastal hazard screening index."""
    v_score = min(result["mean_abs_velocity_ms"] / 0.50, 1.0) * 45.0
    hb_score = min(result["mean_hb_m"] / 1.50, 1.0) * 35.0
    wind_score = min(result["max_wind_ms"] / 15.0, 1.0) * 20.0

    risk = round(min(v_score + hb_score + wind_score, 100.0), 1)

    level = (
        "Low" if risk < 25 else
        "Moderate" if risk < 55 else
        "High" if risk < 80 else
        "Severe"
    )

    return {"risk_pct": risk, "risk_level": level}
