"""
Shared configuration for the Caspian coastal-hazard workflow.

Single source of truth for:
  * file paths (relative to THIS file, so the folder can live anywhere),
  * the station table (name, requested lat/lon, shore-normal direction),
  * physical constants / model parameters,
  * a vectorised haversine helper.

Every script imports from here, so station names can no longer drift apart
between run_caspian.py, simulate_caspian.py, risk_point_sim.py and the CSVs.
"""
from pathlib import Path

import numpy as np

try:
    BASE_DIR = Path(__file__).resolve().parent
except NameError:  # e.g. pasted into a notebook / interactive console
    BASE_DIR = Path.cwd()

OPER_FILE = BASE_DIR / "data_stream-oper_stepType-instant.nc"   # u10, v10
WAVE_FILE = BASE_DIR / "data_stream-wave_stepType-instant.nc"   # swh, mwd
SUMMARY_CSV = BASE_DIR / "caspian_summary.csv"
SIM_CSV = BASE_DIR / "caspian_simulation.csv"
PLOT_PNG = BASE_DIR / "caspian_comparison.png"

# --------------------------------------------------------------------------
# Stations.
#   lat/lon          : REQUESTED point (not the ERA5 cell actually used).
#   shore_normal_deg : direction the shore-normal points TOWARD THE SEA,
#                      degrees clockwise from true north. Same convention as
#                      ERA5 `mwd` (direction waves come FROM), so
#                      alpha = mwd - shore_normal_deg.
#   note             : caveat printed by risk_point_sim.py.
# Station names are the exact strings already used in caspian_summary.csv.
# --------------------------------------------------------------------------
STATIONS = {
    "Anzali (Gilan)": {
        "lat": 37.55, "lon": 49.45, "shore_normal_deg": 25.0,
        "note": "Open-water point; nearest ERA5 wave cell is ~7 km away (0.5 deg grid).",
    },
    "Nowshahr_Offshore (Mazandaran)": {
        "lat": 37.00, "lon": 51.50, "shore_normal_deg": 0.0,
        "note": "Deep-water OFFSHORE proxy, tens of km from the beach - not a surf-zone value.",
    },
    "Babolsar (Mazandaran)": {
        "lat": 36.75, "lon": 52.68, "shore_normal_deg": 0.0,
        "note": "Requested point is an exact half-cell tie on the 0.5 deg grid; "
                "the wave cell used is ~32 km away. Treat as offshore proxy.",
    },
    "Gomishan_Offshore (Golestan)": {
        "lat": 37.50, "lon": 53.00,
        # ASSUMPTION: the shipped CSV effectively used 0 deg (the old 270 deg value
        # belonged to a 'Gomishan_GorganBay' key that never matched). 0 deg keeps the
        # shipped numbers unchanged. 270 deg only makes sense for the west-facing
        # Gorgan Bay shore, which this open-sea point is NOT.
        "shore_normal_deg": 0.0,
        "note": "Open south-east Caspian point, NOT in Gorgan Bay; shore normal is an assumption.",
    },
}

# --------------------------------------------------------------------------
# Physical constants / model parameters
# --------------------------------------------------------------------------
G = 9.81
RHO = 1000.0          # NB: fresh-water value; Caspian is brackish (~1010-1013). Minor.
RHO_S = 2650.0
POROSITY = 0.40
GAMMA = 0.78          # breaker index Hb/db
K_CERC = 0.39         # CERC coefficient for SIGNIFICANT wave height
DB_ASSUMED = 2.5      # m, assumed breaking depth (Hb cap = GAMMA*DB_ASSUMED)

# Longshore-velocity coefficient in  Vl = C_VEL * sqrt(g*Hb) * sin(2*alpha).
# Longuet-Higgins/Komar form: C_VEL = 20.7 * m  (m = beach slope).
# The shipped value 0.015 corresponds to m = 0.0007 (1:1400) which is unrealistically flat;
# real beaches (m ~ 0.01-0.05) give C_VEL ~ 0.2-1.0. Set BEACH_SLOPE to a measured value to
# use the physical form; None keeps the shipped 0.015 so existing outputs are reproducible.
C_VEL = 0.015
BEACH_SLOPE = None

MAX_SEARCH_KM = 100.0  # max distance for the nearest-valid-sea-cell fallback


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in km. Works with scalars or numpy arrays."""
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(lon2) - np.radians(lon1)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))
