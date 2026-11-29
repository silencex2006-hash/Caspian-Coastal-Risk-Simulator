"""
Step 1 - Extract ERA5 wind / wave statistics for every station in caspian_config.STATIONS
and write caspian_summary.csv.

Fixes vs. the previous version
  * paths are relative to this file (no more ~/Desktop/Caspian_Code),
  * variables are looked up by explicit name - no silent "first variable in the file" guess,
  * the nearest-VALID-sea-cell fallback described in the README is actually implemented,
    and the shift distance / fallback flag / wind cell are written to the CSV,
  * `.sel(method="nearest")` tie-breaking is replaced by a deterministic haversine search,
  * time coverage of both files is printed and a mismatch is flagged,
  * station table comes from caspian_config.py (single source of truth).
"""
import warnings

import numpy as np
import pandas as pd

from caspian_config import (MAX_SEARCH_KM, OPER_FILE, STATIONS,
                            SUMMARY_CSV, WAVE_FILE, haversine_km)

ALIASES = {
    "swh": ["swh", "significant_height_of_combined_wind_waves_and_swell"],
    "mwd": ["mwd", "mean_wave_direction"],
    "u10": ["u10", "10m_u_component_of_wind"],
    "v10": ["v10", "10m_v_component_of_wind"],
}


# ---------------------------------------------------------------- helpers (numpy only)
def pick_var(ds, key, label):
    for cand in ALIASES[key]:
        if cand in ds.data_vars:
            return cand
    raise KeyError(f"Variable '{key}' not found in {label}. Available: {list(ds.data_vars)}")


def pick_dim(ds, options, what, label):
    for o in options:
        if o in ds.coords or o in ds.dims:
            return o
    raise KeyError(f"No {what} coordinate ({options}) in {label}. Found: {list(ds.coords)}")


def valid_mask_2d(da, lat_dim, lon_dim):
    """True where the cell has at least one finite value over all non-spatial dims."""
    nn = da.notnull()
    other = [d for d in da.dims if d not in (lat_dim, lon_dim)]
    if other:
        nn = nn.any(dim=other)
    return nn.transpose(lat_dim, lon_dim).values


def pick_cell(lat, lon, LAT, LON, mask, max_km):
    """
    Nearest cell by great-circle distance.
    Returns (i, j, distance_km, fallback_used) or None.
    mask=None -> any cell is acceptable. Otherwise only cells with mask=True are
    acceptable (nearest VALID sea cell) and anything beyond max_km is rejected.
    fallback_used=True when the chosen cell differs from the geometrically nearest one.
    """
    d = haversine_km(lat, lon, LAT, LON)
    geo = np.unravel_index(int(np.argmin(d)), d.shape)
    if mask is None:
        return int(geo[0]), int(geo[1]), float(d[geo]), False
    dv = np.where(mask, d, np.inf)
    if not np.isfinite(dv.min()):
        return None
    val = np.unravel_index(int(np.argmin(dv)), d.shape)
    if d[val] > max_km:
        return None
    return int(val[0]), int(val[1]), float(d[val]), bool(val != geo)


def nan_stat(fn, arr):
    a = np.asarray(arr, dtype=float)
    a = a[np.isfinite(a)]
    return float(fn(a)) if a.size else float("nan")


def circ_mean_deg(deg):
    a = np.asarray(deg, dtype=float)
    a = np.deg2rad(a[np.isfinite(a)])
    if a.size == 0:
        return float("nan")
    v = float(np.rad2deg(np.arctan2(np.mean(np.sin(a)), np.mean(np.cos(a)))) % 360.0)
    return 0.0 if v >= 360.0 - 1e-9 else v   # avoid 360.0 from float round-off


def time_span(ds):
    for n in ("valid_time", "time"):
        if n in ds.coords and ds[n].size:
            v = ds[n].values
            return str(v.min())[:16], str(v.max())[:16], int(v.size)
    return None


# ---------------------------------------------------------------- main
def main():
    import xarray as xr  # imported here so the helpers above are testable without xarray

    for f in (OPER_FILE, WAVE_FILE):
        if not f.exists():
            raise FileNotFoundError(f"Missing input file: {f}\n(keep the .nc files next to this script)")

    ds_oper = xr.open_dataset(OPER_FILE, engine="h5netcdf")
    ds_wave = xr.open_dataset(WAVE_FILE, engine="h5netcdf")

    swh_n, mwd_n = pick_var(ds_wave, "swh", "wave file"), pick_var(ds_wave, "mwd", "wave file")
    u_n, v_n = pick_var(ds_oper, "u10", "oper file"), pick_var(ds_oper, "v10", "oper file")
    w_lat = pick_dim(ds_wave, ["latitude", "lat"], "latitude", "wave file")
    w_lon = pick_dim(ds_wave, ["longitude", "lon"], "longitude", "wave file")
    o_lat = pick_dim(ds_oper, ["latitude", "lat"], "latitude", "oper file")
    o_lon = pick_dim(ds_oper, ["longitude", "lon"], "longitude", "oper file")

    swh, mwd = ds_wave[swh_n], ds_wave[mwd_n]
    wind_speed = np.sqrt(ds_oper[u_n] ** 2 + ds_oper[v_n] ** 2)   # m/s, scalar speed

    # Time coverage: wave and wind statistics must refer to the same period.
    ts_w, ts_o = time_span(ds_wave), time_span(ds_oper)
    print(f"Wave file time span : {ts_w}")
    print(f"Wind file time span : {ts_o}")
    if ts_w != ts_o:
        print("WARNING: wave and wind files cover different periods/time steps - "
              "wind and wave statistics are NOT directly comparable.")

    wlats, wlons = swh[w_lat].values.astype(float), swh[w_lon].values.astype(float)
    olats, olons = wind_speed[o_lat].values.astype(float), wind_speed[o_lon].values.astype(float)
    WLAT, WLON = np.meshgrid(wlats, wlons, indexing="ij")
    OLAT, OLON = np.meshgrid(olats, olons, indexing="ij")

    # Sea mask for waves: cell must have finite swh AND mwd somewhere in time.
    wave_mask = valid_mask_2d(swh, w_lat, w_lon) & valid_mask_2d(mwd, w_lat, w_lon)
    wind_mask = valid_mask_2d(wind_speed, o_lat, o_lon)

    rows = []
    for name, st in STATIONS.items():
        lat, lon = st["lat"], st["lon"]

        wc = pick_cell(lat, lon, WLAT, WLON, wave_mask, MAX_SEARCH_KM)
        oc = pick_cell(lat, lon, OLAT, OLON, wind_mask, np.inf)

        if wc is None:
            print(f"WARNING: no valid wave cell within {MAX_SEARCH_KM:.0f} km of {name}")
            hs = dirs = np.array([np.nan])
            wave_lat = wave_lon = shift = float("nan")
            fallback = 0
        else:
            wi, wj, shift, fb = wc
            hs = swh.isel({w_lat: wi, w_lon: wj}).values
            dirs = mwd.isel({w_lat: wi, w_lon: wj}).values
            wave_lat, wave_lon, fallback = float(wlats[wi]), float(wlons[wj]), int(fb)
            if fb:
                print(f"NOTE: {name}: nearest cell had no wave data -> nearest valid sea cell "
                      f"({wave_lat}, {wave_lon}) used, {shift:.1f} km from requested point.")
            if shift > 25:
                print(f"WARNING: {name}: wave cell is {shift:.1f} km from the requested point "
                      f"- statistics describe offshore conditions.")

        oi, oj, _, _ = oc
        ws = wind_speed.isel({o_lat: oi, o_lon: oj}).values

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            rows.append({
                "Station": name,
                "Wave_Lat": wave_lat,
                "Wave_Lon": wave_lon,
                "Mean_Hs_m": round(nan_stat(np.mean, hs), 3),
                "Max_Hs_m": round(nan_stat(np.max, hs), 3),
                "Mean_Wave_Dir_deg": round(circ_mean_deg(dirs), 1),
                "Mean_Wind_ms": round(nan_stat(np.mean, ws), 2),
                "Max_Wind_ms": round(nan_stat(np.max, ws), 2),
                # appended columns (old readers that select by name are unaffected)
                "lat": lat,
                "lon": lon,
                "Wave_Shift_km": round(shift, 1) if np.isfinite(shift) else float("nan"),
                "Wave_Fallback": fallback,
                "Wind_Lat": float(olats[oi]),
                "Wind_Lon": float(olons[oj]),
            })

    df = pd.DataFrame(rows)
    print("\n=== Caspian Summary ===")
    print(df.to_string(index=False))
    df.to_csv(SUMMARY_CSV, index=False)
    print(f"\nSaved successfully to {SUMMARY_CSV}")


if __name__ == "__main__":
    main()
