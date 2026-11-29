import sys
from pathlib import Path

import streamlit as st
import pandas as pd
import xarray as xr

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.ui import load_styles, render_brand_header, render_research_notice
from caspian_config import (
    STATIONS, G, RHO, RHO_S, POROSITY, GAMMA,
    K_CERC, DB_ASSUMED, C_VEL, BEACH_SLOPE, MAX_SEARCH_KM
)

st.set_page_config(
    page_title="Methodology | Caspian Marine Intelligence",
    page_icon="📐",
    layout="wide",
)

load_styles()

render_brand_header(
    "SCIENTIFIC METHODOLOGY",
    "Data provenance, hydrodynamic equations, model assumptions and reproducibility."
)
render_research_notice()

st.markdown("""
<div style="background:linear-gradient(120deg,#102b43,#0b1c30 65%,#10394a);
border:1px solid rgba(56,214,232,.24);border-radius:15px;
padding:22px 24px;margin:8px 0 20px 0;">
<div style="color:#38d6e8;font:500 11px 'DM Mono',monospace;letter-spacing:2px;">
SCIENTIFIC DOCUMENTATION / RESEARCH EDITION
</div>
<div style="color:#e8f2f8;font-size:26px;font-weight:780;margin-top:8px;">
Scientific Framework & Model Documentation
</div>
<div style="color:#91aabd;font-size:13px;margin-top:8px;">
Southern Caspian Sea · ERA5 Reanalysis · Coastal Hydrodynamic Screening
</div>
</div>
""", unsafe_allow_html=True)

st.warning(
    "This document describes the implementation currently present in the project source code. "
    "It does not imply field validation, operational forecasting, or calibrated beach-safety prediction."
)

st.markdown("## 01 / Research framework")

st.markdown("""
CASPIAN MARINE INTELLIGENCE is a research application for examining ERA5 wind and wave
conditions at selected locations along the southern Caspian Sea.

The workflow combines three analytical stages:

1. **Environmental forcing:** extraction of ERA5 wind and wave variables.
2. **Hydrodynamic screening:** calculation of relative wave angle, a simplified breaker-height
   proxy, longshore velocity and a simplified sediment-transport estimate.
3. **Relative hazard screening:** calculation of a weighted index from wave, current and wind indicators.

The application supports four predefined study locations and user-defined coordinates.
For custom coordinates, the engine selects nearby valid ERA5 grid cells rather than
interpolating the environmental fields to the exact requested coordinate.

The results are intended for preliminary research and comparison under consistent assumptions.
They are not direct measurements at a beach, swimmer-level exposure estimates or real-time warnings.
""")

@st.cache_data(show_spinner=False)
def load_methodology_data_profile():
    files = [
        ROOT / 'data_stream-oper_stepType-instant.nc',
        ROOT / 'data_stream-wave_stepType-instant.nc',
    ]
    profiles = []
    for path in files:
        with xr.open_dataset(path, engine='h5netcdf') as ds:
            times = pd.to_datetime(ds['valid_time'].values)
            intervals = times.to_series().diff().dropna().dt.total_seconds() / 3600
            profiles.append({
                'count': len(times),
                'start': times.min(),
                'end': times.max(),
                'interval': float(intervals.median()) if not intervals.empty else float('nan'),
                'months': sorted(set(int(month) for month in times.month)),
            })
    return profiles

try:
    wind_profile, wave_profile = load_methodology_data_profile()
    paired_count = min(wind_profile['count'], wave_profile['count'])
    interval_text = f"{wind_profile['interval']:g} hours"
    represented_month_count = len(wind_profile['months'])
except Exception as error:
    st.error(f'ERA5 metadata could not be loaded: {error}')
    wind_profile = {'count': 0, 'months': []}
    wave_profile = {'count': 0, 'months': []}
    paired_count = 0
    interval_text = 'Unavailable'
    represented_month_count = 0

with st.container(key='methodology_profile_metrics'):
    a, b = st.columns(2)
    a.metric('Paired ERA5 records', f'{paired_count:,}')
    b.metric('Sampling interval', interval_text)
    c, d = st.columns(2)
    c.metric('Represented months', represented_month_count)
    d.metric('Configured locations', len(STATIONS))
if wind_profile['count'] != wave_profile['count'] or wind_profile['months'] != wave_profile['months']:
    st.warning('Wind and wave dataset metadata differ. Confirm timestamp alignment before interpreting paired results.')

st.markdown("## 02 / Data sources and temporal coverage")

st.markdown("""
The project uses two NetCDF files containing ERA5 reanalysis fields distributed through
the Copernicus Climate Change Service Climate Data Store.

| Dataset field | Description | Unit / convention |
|---|---|---|
| `u10` | 10 m eastward wind component | m/s |
| `v10` | 10 m northward wind component | m/s |
| `swh` | Significant height of combined wind waves and swell | m |
| `mwd` | Mean wave direction | Degrees clockwise from true north; direction waves come FROM |
| `mwp` | Mean wave period | s; present in the input but not used by the current point engine |

Wind speed is derived from the two wind components:
""")

st.latex(r"U_{10}(t)=\sqrt{u_{10}(t)^2+v_{10}(t)^2}")

st.markdown("""
### Temporal coverage

The supplied files contain 492 paired six-hourly timestamps from 1 January 2006
through 31 October 2006. The represented months are January, April, July and October.

The time series is not continuous throughout the year. It must not be interpreted
as a complete annual climatology.

The engine checks that wind and wave timestamps match before calculating a point.
Wave observations are paired using finite significant wave height and wave direction.
Wind statistics use finite wind-speed values from the selected wind cell.

`Max_Wind_ms` represents maximum hourly instantaneous wind speed in the sampled data.
It is not a gust measurement.
""")

st.markdown("## 03 / Spatial methodology")

st.markdown("""
The requested coordinate and the actual ERA5 grid-cell coordinate are separate.
The engine selects the nearest valid cell using great-circle distance.

The haversine relation is:
""")

st.latex(r"""
a=\sin^2\left(\frac{\Delta\phi}{2}\right)
+\cos(\phi_1)\cos(\phi_2)\sin^2\left(\frac{\Delta\lambda}{2}\right)
""")
st.latex(r"""
d=2R\arcsin(\sqrt{a}), \qquad R=6371\ \mathrm{km}
""")

st.markdown("""
Latitude and longitude are converted to radians before evaluating the equation.

**Wave-cell selection:** a cell is eligible if it contains at least one valid significant
wave-height value and at least one valid mean-wave-direction value. The nearest eligible
cell is selected, subject to a maximum search distance of 100 km.

**Wind-cell selection:** a cell is eligible if its derived wind-speed series contains
at least one valid value. In the current engine, the wind-cell search uses an unlimited
distance threshold (`np.inf`). The 100 km limit therefore applies to wave-cell selection,
not to the wind-cell fallback.

The approximate grid spacing is 0.50° for wave data and 0.25° for wind data.
The selected cell coordinates and their distances from the requested coordinate are
returned for spatial-representativeness assessment.

A nearby valid grid cell does not establish that the requested coordinate is a suitable
beach or swimming location.
""")

st.markdown("## 04 / Wave direction and relative incidence")

st.markdown("""
ERA5 `mwd` is a coming-from direction: it indicates where the waves arrive from,
measured clockwise from true north.

`shore_normal_deg` is the direction in which the shore normal points toward the sea,
using the same angular convention.

The relative wave angle is:
""")

st.latex(
    r"\alpha(t)=\operatorname{wrap}_{[-180^\circ,180^\circ)}"
    r"\left(mwd(t)-\theta_n\right)"
)

st.markdown("""
The wrapping operation maps angles to [-180°, 180°).

Observations for which `|α| ≥ 90°` are classified by the current implementation as
landward-facing. Their wave-driven longshore velocity and sediment-transport
contributions are set to zero.

The configured shore-normal directions are assumptions, not locally surveyed shoreline
orientations. Custom-coordinate results depend directly on the direction supplied by the user.
""")

st.markdown("## 05 / Breaker-height proxy")

st.markdown("""
The engine calculates a simplified breaker-height proxy using a depth-limited cap:
""")

st.latex(r"H_b(t)=\min\left(H_s(t),\gamma d_b\right)")

st.markdown(f"""
The configured breaker index is `γ = {GAMMA}` and the assumed breaking depth is
`d_b = {DB_ASSUMED:.2f} m`.

The resulting maximum breaker-height proxy is:
""")

st.latex(rf"H_{{b,\max}}={GAMMA}\times{DB_ASSUMED}={GAMMA * DB_ASSUMED:.2f}\ \mathrm{{m}}")

st.markdown("""
This is not a complete wave-transformation model. The current engine does not calculate
local bathymetric refraction, shoaling, spectral transformation, wave setup or a
spatially varying surf-zone breaking location.

The result must therefore be interpreted as a simplified proxy under an assumed depth,
not as a locally validated surf-zone measurement.
""")

st.markdown("## 06 / Longshore-current estimate")

st.markdown("""
The engine uses a simplified Longuet-Higgins/Komar-style relationship:
""")

st.latex(
    r"V_l(t)=C_{VEL}\sqrt{gH_b(t)}"
    r"\sin\left(2\alpha(t)\right)"
)

st.markdown(f"""
Configured values:

- Gravitational acceleration: `g = {G:.2f} m/s²`
- Current coefficient: `C_VEL = {C_VEL}`
- Configured beach slope: `BEACH_SLOPE = {BEACH_SLOPE}`

If a beach slope is provided, the engine calculates `C_VEL = 20.7 × BEACH_SLOPE`.
In the current configuration the beach slope is `None`, so the fixed coefficient
`0.015` is used.

The project configuration notes that this fixed value corresponds to an extremely
flat implied beach slope. It is retained for reproducibility of the existing outputs;
it is not a measured local slope.

For landward-facing observations (`|α| ≥ 90°`), the engine sets longshore velocity to zero.
""")

st.markdown("### Time-series summaries")

st.latex(r"\overline{V_l}=\frac{1}{N}\sum_{i=1}^{N}V_l(t_i)")
st.latex(r"\overline{|V_l|}=\frac{1}{N}\sum_{i=1}^{N}|V_l(t_i)|")

st.markdown("""
The signed mean velocity preserves direction. Positive and negative episodes may cancel,
so the signed mean can be small even when individual currents are stronger.

Mean absolute velocity represents the average current magnitude and is the current-intensity
input to the relative hazard index. The engine also reports the 95th percentile of absolute
velocity as a high-end sample statistic.

The project convention defines positive transport as drift to the left when facing the sea.
This interpretation depends on the configured shore-normal direction.
""")

st.markdown("## 07 / Simplified sediment-transport estimate")

st.markdown("""
The engine applies a CERC-style expression using significant-wave-height scaling:
""")

st.latex(r"""
Q(t)=
\frac{K_{CERC}\rho\sqrt{g}}
{16\sqrt{\gamma}(\rho_s-\rho)(1-p)}
H_b(t)^{5/2}\sin(2\alpha(t))
""")

st.markdown(f"""
| Parameter | Configured value |
|---|---:|
| `K_CERC` | {K_CERC} |
| Water density `ρ` | {RHO} kg/m³ |
| Sediment density `ρₛ` | {RHO_S} kg/m³ |
| Porosity `p` | {POROSITY} |
| Breaker index `γ` | {GAMMA} |
| Gravity `g` | {G} m/s² |

The configured water density is a fresh-water approximation. The Caspian Sea is brackish,
so this parameter is a simplifying assumption.

For landward-facing observations, the signed transport contribution is set to zero.
The engine averages the time-resolved transport rate and scales it by the seconds in a
mean Gregorian year:
""")

st.latex(
    r"Q_{\mathrm{annual\ equivalent}}="
    r"\overline{Q}\times(365.25\times24\times3600)"
)

st.markdown("""
This is an annual-equivalent rate extrapolated from the available sampled-period mean.
It is not a measured full-year sediment volume.

The project also retains a legacy estimate calculated from period-mean inputs.
Because the transport expression is nonlinear, applying it to averaged inputs can
produce a different result from calculating each time step and then averaging.
The time-resolved estimate is the primary interpretation in the current workflow.
""")

st.markdown("## 08 / Relative coastal-hazard screening index")

st.markdown("""
For valid wave data, the current point engine calculates three capped components:
""")

st.latex(r"S_V=45\min\left(\frac{\overline{|V_l|}}{0.50},1\right)")
st.latex(r"S_H=35\min\left(\frac{\overline{H_b}}{1.50},1\right)")
st.latex(r"S_W=20\min\left(\frac{U_{10,\max}}{15.0},1\right)")
st.latex(r"R=\min(S_V+S_H+S_W,100)")

st.markdown("""
| Index | Display category |
|---:|---|
| Below 25 | Low |
| 25 to below 55 | Moderate |
| 55 to below 80 | High |
| 80 to 100 | Severe |

The weights (45, 35, 20), reference values and category thresholds are expert-judgement
choices. They have not been calibrated against local incident records, measured currents,
lifeguard reports or beach-specific observations.

The index is a relative screening score. It is not a probability of drowning, a rip-current
forecast, a swimmer-exposure model or an operational warning level.

The legacy `risk_point_sim.py` workflow contains a wind-only fallback for rows with missing
wave-derived fields. That behaviour is distinct from the current custom-coordinate
`caspian_engine.calculate_risk()` implementation. The two paths should not be assumed
to have identical missing-data behaviour.
""")

st.markdown("## 09 / Configured study locations")

station_rows = []
for name, cfg in STATIONS.items():
    station_rows.append({
        "Study location": name,
        "Latitude": cfg["lat"],
        "Longitude": cfg["lon"],
        "Shore normal (°)": cfg["shore_normal_deg"],
        "Configuration note": cfg.get("note", ""),
    })

st.markdown('### PREDEFINED STATION DIRECTORY')
for station in station_rows:
    with st.container(border=True):
        st.markdown(f"**{station['Study location']}**")
        st.markdown(
            f"Latitude: `{station['Latitude']:.4f}°`  \n"
            f"Longitude: `{station['Longitude']:.4f}°`  \n"
            f"Shore normal: `{station['Shore normal (°)']:.1f}°`"
        )
        if station['Configuration note']:
            st.caption(station['Configuration note'])

station_df = pd.DataFrame(station_rows)

st.markdown("""
The requested station coordinate and the actual ERA5 grid-cell coordinate are separate.
Some locations use offshore proxy cells. The distance between the requested coordinate
and selected wave cell must be considered when interpreting results.

The configured station notes identify specific caveats for Anzali, Nowshahr, Babolsar
and Gomishan.
""")

st.markdown("## 10 / Assumptions, uncertainty and limitations")

limitations = [
    ("Temporal sampling", "Only January, April, July and October 2006 are represented. The record is not a continuous year."),
    ("Grid representativeness", "The model uses nearest valid cells rather than local observations or spatial interpolation."),
    ("Offshore-to-surf-zone transfer", "The engine does not transform offshore waves through local bathymetry, refraction or shoaling."),
    ("Bathymetry and morphology", "No surveyed bathymetry, beach bars, troughs, shoreline profiles or varying breaking depth are included."),
    ("Beach slope", "The active fixed velocity coefficient is an assumption; local beach slope has not been measured."),
    ("Shore-normal direction", "Station shore normals are configured assumptions. Custom-point results depend on the user-supplied direction."),
    ("Water density", "The configured density is 1000 kg/m³, a fresh-water approximation."),
    ("Sediment model", "The CERC-style estimate is simplified and has not been calibrated against local sediment measurements."),
    ("Hazard index", "Weights and thresholds are unvalidated expert-judgement choices."),
    ("Missing data", "Wave and wind validity are handled separately. A nearby valid cell does not prove local beach representativeness."),
    ("Unmodelled processes", "Tides, rip-current cells, wave-current interaction, beach morphology, swimmer exposure and lifeguard coverage are not represented."),
]

for heading, detail in limitations:
    with st.expander(heading):
        st.write(detail)

st.markdown("## 11 / Reproducibility and software workflow")

st.markdown("""
The project centralizes file paths, station definitions, physical constants and shared
settings in `caspian_config.py`. The reusable custom-coordinate calculation is implemented
in `caspian_engine.py`.

The predefined-station command-line workflow is:

1. `run_caspian.py` — extract wind and wave statistics at configured stations.
2. `simulate_caspian.py` — perform time-resolved hydrodynamic and sediment calculations.
3. `plot_caspian.py` — generate the station-comparison figure.
4. `risk_point_sim.py` — evaluate the legacy CSV-based relative screening index.

The Streamlit application uses `caspian_engine.calculate_point()` and
`caspian_engine.calculate_risk()` for custom-coordinate analysis.

For reproducible analysis, retain the input NetCDF files, project configuration,
software dependencies, selected coordinate, shore-normal assumption and exact
project version used for each run.
""")

st.markdown("## 12 / Data attribution and scientific references")

st.markdown("""
### Data attribution

The meteorological and wave reanalysis inputs are ERA5 products produced by ECMWF
and distributed through the Copernicus Climate Change Service Climate Data Store.

The dataset-specific citation, DOI, access date and licence information should be
retained from the exact downloaded product records.

### Model references and provenance

The project source identifies the longshore-velocity relationship as a
Longuet-Higgins/Komar-style form and the sediment-transport relationship as a
CERC-style formulation. The configured CERC coefficient is documented as being
for significant wave height.

The supplied project files do not contain complete bibliographic records for these
formulations. Full article titles, journal details, page ranges and DOIs must be
verified by the project authors before formal academic publication.

No unverified bibliographic details are invented on this page.

The equations and parameter values are transcribed from the current project
configuration and calculation engine. Documentation of an equation does not
constitute validation of that equation for the local Caspian coast.
""")

st.markdown("## 13 / Future scientific development")

st.markdown("""
The following improvements are future research directions and are **not implemented**
in the current engine:

- Add validated bathymetry and shoreline geometry.
- Survey local shore-normal directions and beach slopes.
- Transform offshore waves toward the surf zone using appropriate shoaling and refraction methods.
- Evaluate alternative current and sediment-transport formulations.
- Add uncertainty propagation and sensitivity analysis for depth, slope, density,
  CERC coefficient and shore-normal direction.
- Compare model outputs with field measurements, wave gauges, current meters,
  sediment observations or documented coastal incidents.
- Expand temporal coverage and assess seasonal and interannual representativeness.
- Develop a separate validated safety model only if suitable beach-scale data and
  independent validation records become available.
""")

st.divider()
st.markdown("### RESEARCH USE & SAFETY STATEMENT")
st.error(
    "CASPIAN MARINE INTELLIGENCE is a research and preliminary-screening application. "
    "Its relative index is unvalidated and must not be used as the sole basis for swimming, "
    "rescue, engineering design, public warnings or other safety-critical decisions."
)
st.caption("CASPIAN MARINE INTELLIGENCE | METHODOLOGY | SCIENTIFIC DOCUMENTATION")

