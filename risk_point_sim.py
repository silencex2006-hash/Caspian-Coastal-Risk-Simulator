"""
Step 4 - Relative drowning / rip & longshore hazard index (0-100 %) for a point or station.

Usage
    python risk_point_sim.py                       # runs three built-in examples
    python risk_point_sim.py --lat 37.52 --lon 49.48
    python risk_point_sim.py --station Babolsar
    python risk_point_sim.py --station "Anzali (Gilan)"

Fixes vs. the previous version
  * station coordinates come from caspian_config.STATIONS, whose names match the CSV
    (before, 'Nowshahr (Mazandaran)' / 'Gomishan_GorganBay (Golestan)' never matched the CSV, so
    the default Example 3 crashed with IndexError),
  * station-name search uses literal matching (regex=False) - names containing "(" used to
    return "Station not found" for their own full name,
  * coordinate lookup now has a distance guard (warn > 40 km, refuse > 100 km); previously ANY
    coordinate on Earth was silently mapped to the nearest of four stations,
  * wind-only branch: the unreachable `min(..., 40)` cap is replaced by the true maximum (30 %),
  * the ERA5 wave-cell shift and the station's offshore-proxy caveat are printed.

The index is a RELATIVE, UNVALIDATED screening score built from period-mean/-max ERA5 values.
It is not a rip-current forecast (no bathymetry, tide-free Caspian, no bar/trough information).
"""
import argparse

import numpy as np
import pandas as pd

from caspian_config import SIM_CSV, STATIONS, haversine_km

WARN_KM = 40.0
REFUSE_KM = 100.0

# Index weights/normalisations (duplicated in the HTML UI - keep both in sync).
V_REF, HB_REF, WIND_REF = 0.50, 1.50, 15.0      # m/s, m, m/s -> saturate at 100 % of that term
W_V, W_HB, W_WIND = 45.0, 35.0, 20.0
WIND_ONLY_FACTOR = 1.5                           # max = W_WIND * 1.5 = 30 %


def _num(x, default=0.0):
    return float(x) if pd.notna(x) else default


def compute_drowning_hazard(row):
    """Return (risk_pct, level, story) for one row of caspian_simulation.csv."""
    # Use mean absolute velocity for current intensity.
    # Fall back to the legacy signed-mean magnitude for older CSV files.
    v_abs = _num(
        row.get("Mean_Abs_Longshore_Vel_ms"),
        abs(_num(row["Longshore_Vel_ms"]))
    )
    v_signed = _num(row["Longshore_Vel_ms"])
    v_p95 = _num(row.get("P95_Abs_Longshore_Vel_ms"), 0.0)
    hb = _num(row["Hb_est_m"])
    mean_w = _num(row["Mean_Wind_ms"])
    max_w = _num(row["Max_Wind_ms"])

    v_score = min(v_abs / V_REF, 1.0) * W_V
    hb_score = min(hb / HB_REF, 1.0) * W_HB
    wind_score = min(max_w / WIND_REF, 1.0) * W_WIND

    wave_fields = [
        "Hb_est_m",
        "Alpha_deg",
        "Longshore_Vel_ms",
        "Sediment_Q_m3_yr"
    ]
    has_wave = all(
        pd.notna(row.get(field)) and
        __import__("math").isfinite(float(row[field]))
        for field in wave_fields
    )
    if not has_wave:
        risk_pct = round(wind_score * WIND_ONLY_FACTOR, 1)
        level = "Uncertain / Wind-Only Estimate (Wave Data NaN)"
        story = (
            f"ERA5 wave data is missing (NaN) at this point, while Mean Wind = {mean_w:.2f} m/s "
            f"and Max (hourly) Wind = {max_w:.2f} m/s. Longshore current cannot be computed "
            f"without wave data; strong wind can still generate sudden chop/waves."
        )
        return risk_pct, level, story

    risk_pct = round(min(v_score + hb_score + wind_score, 100.0), 1)
    level = ("Low" if risk_pct < 25 else "Moderate" if risk_pct < 55
             else "High" if risk_pct < 80 else "Severe")

    direction_txt = ("positive (drift to the LEFT when facing the sea)" if row["Longshore_Vel_ms"] >= 0
                     else "negative (drift to the RIGHT when facing the sea)")
    q_equiv = _num(row["Sediment_Q_m3_yr"])
    story = (
        f"Estimated Hb = {hb:.3f} m with wave angle Alpha = {row['Alpha_deg']:.1f} deg. "
        f"Mean signed longshore velocity = {v_signed:.4f} m/s ({direction_txt}); "
        f"mean absolute velocity = {v_abs:.4f} m/s; "
        f"95th-percentile absolute velocity = {v_p95:.4f} m/s. "
        f"Sediment transport rate annual-equivalent from the available sampled period "
        f"= {q_equiv:.1f} m^3/yr (not a measured full-year total). "
        f"Maximum hourly wind speed = {max_w:.2f} m/s. "
    )
    if str(row.get("Status", "OK")).startswith("Landward"):
        story += "Mean wave direction points from the land side; no wave-driven longshore drift is assumed."
    elif abs(row["Alpha_deg"]) >= 10:
        story += ("Oblique wave incidence strengthens alongshore drift, increasing the chance "
                  "of swimmers being carried laterally along the coast.")
    else:
        story += ("Near-normal wave incidence keeps mean alongshore drift relatively mild, "
                  "though storm waves or local currents still require caution.")
    return risk_pct, level, story


def _select_by_name(df, station_name):
    names = df["Station"].astype(str)
    hit = df[names.str.lower() == station_name.lower()]
    if hit.empty:
        hit = df[names.str.contains(station_name, case=False, na=False, regex=False)]
    if hit.empty:
        print("Station not found. Available stations:", list(df["Station"]))
        return None
    if len(hit) > 1:
        print(f"'{station_name}' is ambiguous. Matches:", list(hit["Station"]))
        return None
    return hit.iloc[0]


def evaluate_point(lat=None, lon=None, station_name=None, verbose=True):
    if not SIM_CSV.exists():
        raise FileNotFoundError(f"{SIM_CSV} not found - run run_caspian.py and simulate_caspian.py first.")
    df = pd.read_csv(SIM_CSV)

    if station_name is not None:
        row = _select_by_name(df, station_name)
        if row is None:
            return None
        dist_info = "Direct station selection"
        dist_km = 0.0
    elif lat is not None and lon is not None:
        if not (np.isfinite(lat) and np.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
            print(f"Invalid coordinates: lat={lat}, lon={lon}")
            return None
        cand = [(haversine_km(lat, lon, s["lat"], s["lon"]), n)
                for n, s in STATIONS.items() if n in set(df["Station"])]
        if not cand:
            print("No configured station is present in", SIM_CSV.name)
            return None
        dist_km, best = min(cand)
        if dist_km > REFUSE_KM:
            print(f"Point ({lat}, {lon}) is {dist_km:.0f} km from the nearest station ({best}); "
                  f"limit is {REFUSE_KM:.0f} km. No estimate produced.")
            return None
        row = df[df["Station"] == best].iloc[0]
        dist_info = f"Nearest station: {best} (~{dist_km:.1f} km away, input: lat={lat}, lon={lon})"
        if dist_km > WARN_KM:
            dist_info += f"  [WARNING: > {WARN_KM:.0f} km - extrapolation, low confidence]"
    else:
        print("Please provide (lat, lon) or station_name.")
        return None

    risk_pct, level, story = compute_drowning_hazard(row)
    note = STATIONS.get(row["Station"], {}).get("note", "")
    shift = row.get("Wave_Shift_km", np.nan)

    if verbose:
        print("\n" + "=" * 68)
        print(f"Evaluated Station : {row['Station']}")
        print(f"Location Info     : {dist_info}")
        if pd.notna(shift):
            print(f"ERA5 wave cell    : ({row.get('Wave_Lat')}, {row.get('Wave_Lon')}), "
                  f"{shift:.1f} km from the station's requested point")
        if note:
            print(f"Caveat            : {note}")
        print(f"Relative Risk Idx : {risk_pct}%  -->  Hazard Level: {level}")
        print("-" * 68)
        print("Hydrodynamic Summary:")
        print(story)
        print("=" * 68 + "\n")
    return {"station": row["Station"], "risk_pct": risk_pct, "level": level,
            "distance_km": float(dist_km), "story": story}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    ap.add_argument("--station", type=str)
    args = ap.parse_args()

    if args.station or (args.lat is not None and args.lon is not None):
        evaluate_point(lat=args.lat, lon=args.lon, station_name=args.station)
    else:
        evaluate_point(lat=37.52, lon=49.48)                 # near Anzali
        evaluate_point(lat=36.72, lon=52.65)                 # near Babolsar
        evaluate_point(lat=37.45, lon=53.05)                 # near Gomishan offshore point
        evaluate_point(station_name="Anzali (Gilan)")        # exact full name (used to fail)
