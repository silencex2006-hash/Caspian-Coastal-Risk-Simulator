# CASPIAN MARINE INTELLIGENCE
### Ocean Command Center | Advanced Coastal Monitoring & Hydrodynamic Analytics

A Python and Streamlit research platform for exploring ERA5 wind and wave conditions, estimating simplified longshore hydrodynamics and sediment transport, and screening relative coastal hazard along the southern Caspian Sea.

> Research and preliminary screening platform. This software is not an operational marine forecast or validated beach-safety system.

## 1. Platform Overview

The application is organized into six workspaces:

| Workspace | Purpose |
|---|---|
| Mission Control | Study overview, station registry, dataset indicators and analysis summary. |
| Hydrodynamic Lab | Station and custom-coordinate calculations, indicators and time-series analysis. |
| Coastal GIS Explorer | Geospatial exploration of stations, ERA5 grid cells and point analysis. |
| Safety & Risk Intelligence | Relative hazard index, weighted components, thresholds and limitations. |
| Data & Research Center | Dataset inventory, station information, data fields and research exports. |
| Methodology | Scientific workflow, equations, assumptions, uncertainty and reproducibility. |

The GIS workspace offers multiple basemap options. Esri basemap services do not require a user-supplied API key; availability and usage remain subject to provider terms and service conditions.

## 2. Scientific Scope and Data Coverage

The supplied ERA5 files contain 492 paired six-hourly records from January 1 to October 31, 2006. The records cover January, April, July and October only.

These records do not represent a continuous year. Results describe the sampled periods and must not be interpreted as a complete-year climatology or observed annual sediment volumes.

| Variable | Description | Unit |
|---|---|---|
| u10 | 10-metre eastward wind component | m/s |
| v10 | 10-metre northward wind component | m/s |
| swh | Significant wave height | m |
| mwd | Mean wave direction; direction waves come FROM | degrees true |
| mwp | Mean wave period | s |

The supplied wave dataset contains mwp, but the current point-based hydrodynamic calculation does not use it.

ERA5 wind-grid spacing is approximately 0.25 degrees. Wave-grid spacing is approximately 0.5 degrees. Grid-cell values are proxies and are not direct beach measurements.

## 3. Study Locations

| Station | Latitude | Longitude | Shore-normal assumption |
|---|---:|---:|---:|
| Anzali | 37.55 | 49.45 | 25 degrees |
| Nowshahr Offshore | 37.00 | 51.50 | 0 degrees |
| Babolsar | 36.75 | 52.68 | 0 degrees |
| Gomishan Offshore | 37.50 | 53.00 | 0 degrees |

Shore-normal values are assumptions, not locally surveyed shoreline orientations. Gomishan is an offshore proxy.

The selected wave cell is approximately 7.1 km from Anzali, coincident with Nowshahr, approximately 32.1 km from Babolsar, and coincident with the Gomishan offshore coordinate. Babolsar wave statistics therefore represent a distant offshore proxy.

Custom coordinates use nearby valid ERA5 grid cells. A selected cell does not establish that a requested coordinate is a suitable beach or swimming location.

## 4. Hydrodynamic Method

The point-based engine performs time-resolved calculations using the available wave and wind records.

### Grid-cell selection

The engine searches for valid wave-grid cells within the configured maximum distance of 100 km. Wind-grid selection uses the nearest valid wind cell without the same 100 km limit.

Wave validity is based on paired finite significant-wave-height and wave-direction observations. Wind statistics use available finite wind observations.

### Wave direction and relative incidence

ERA5 mwd is the direction waves come FROM, measured clockwise from true north.

Alpha = mwd - shore_normal, wrapped to [-180, 180) degrees.

Observations with an absolute relative angle of at least 90 degrees are treated as landward-facing and their longshore contribution is set to zero.

Positive velocity and sediment transport indicate drift to the left when facing the sea under the configured convention.

### Breaker-height proxy

Hb = min(Hs, GAMMA * DB_ASSUMED)

Configured values are GAMMA = 0.78 and DB_ASSUMED = 2.5 m, giving an upper cap of 1.95 m. This is a simplified depth-limited proxy, not a surf-zone transformation model.

### Longshore velocity

Vl = C_VEL * sqrt(g * Hb) * sin(2 * Alpha)

Angles are converted to radians for the trigonometric calculation. The configured C_VEL is 0.015. If BEACH_SLOPE is configured, the coefficient is defined from 20.7 * BEACH_SLOPE; the supplied configuration leaves BEACH_SLOPE unset.

The model does not resolve local bathymetry, refraction, shoaling, detailed surf-zone circulation or measured beach slope.

### Time-series statistics

The engine reports mean signed velocity, mean absolute velocity, the 95th percentile of absolute velocity, mean breaker-height proxy, positive and negative velocity percentages, landward-wave percentage, valid-wave count and fraction, and wind statistics.

Max_Wind_ms is the maximum hourly instantaneous wind speed in the sampled records. It is not a gust measurement.

## 5. Simplified Sediment Transport

The application uses a CERC-style screening relationship for longshore sediment transport. Configured values include K_CERC = 0.39, RHO = 1000 kg/m3, RHO_S = 2650 kg/m3, POROSITY = 0.40, GAMMA = 0.78 and g = 9.81 m/s2.

The calculation uses the breaker-height proxy and relative wave angle at each available time step. The transport coefficient includes the sqrt(GAMMA) term in its denominator.

Sediment_Q_m3_yr is the time-mean sampled transport rate scaled to an annual-equivalent rate using seconds per year. It is not a measured annual sediment volume and does not represent a continuous full-year simulation.

Sediment_Q_MeanInput_m3_yr is a legacy estimate calculated from period-mean inputs. Because the transport relationship is nonlinear, it can differ substantially from the time-resolved estimate.

The simplified transport estimate has not been validated against local sediment-budget measurements.

## 6. Relative Coastal Hazard Index

The screening index combines three normalized indicators:

```text
Risk = 45 * min(mean absolute velocity / 0.50, 1)
     + 35 * min(mean breaker height / 1.50, 1)
     + 20 * min(max hourly wind speed / 15.0, 1)
```

| Component | Weight | Reference scale |
|---|---:|---:|
| Mean absolute longshore velocity | 45% | 0.50 m/s |
| Mean breaker-height proxy | 35% | 1.50 m |
| Maximum hourly instantaneous wind speed | 20% | 15.0 m/s |

| Score | Category |
|---:|---|
| Below 25 | Low |
| 25 to below 55 | Moderate |
| 55 to below 80 | High |
| 80 or above | Severe |

Weights, reference scales and thresholds are expert-judgement choices. They have not been calibrated against local beach incidents, lifeguard records, measured currents or field observations.

The index is a relative screening score. It is not a probability of drowning, a rip-current forecast, a validated swimming-safety prediction or an operational warning threshold.

The point-based engine requires valid wave-derived indicators for this calculation. The separate legacy risk_point_sim.py workflow may have different fallback behavior; its outputs should not be assumed identical to the current engine.

## 7. Data Exports and Research Workflow

The analytical workspaces provide research-oriented views and CSV exports, including point summaries and time-series outputs.

The command-line workflow for predefined stations is:

```bash
python run_caspian.py
python simulate_caspian.py
python plot_caspian.py
python risk_point_sim.py
```

| Script | Function |
|---|---|
| run_caspian.py | Extracts ERA5 wind and wave statistics for configured stations. |
| simulate_caspian.py | Performs time-resolved hydrodynamic and sediment-transport calculations. |
| plot_caspian.py | Generates station comparison plots. |
| risk_point_sim.py | Runs the separate relative hazard screening workflow. |

Typical generated outputs include caspian_summary.csv, caspian_simulation.csv and caspian_comparison.png. Regenerate outputs when inputs or model configuration change; previously generated files are not automatically synchronized with every interactive analysis.

## 8. Project Structure

```text
Caspian_Code_Working/
|-- app.py
|-- caspian_engine.py
|-- caspian_config.py
|-- run_caspian.py
|-- simulate_caspian.py
|-- risk_point_sim.py
|-- plot_caspian.py
|-- pages/
|   |-- 1_Mission_Control.py
|   |-- 2_Hydrodynamic_Lab.py
|   |-- 3_Coastal_GIS_Explorer.py
|   |-- 4_Safety_Risk_Intelligence.py
|   |-- 5_Data_Research_Center.py
|   |-- 6_Methodology.py
|-- components/ui.py
|-- assets/style.css
|-- requirements.txt
|-- data_stream-oper_stepType-instant.nc
|-- data_stream-wave_stepType-instant.nc
|-- caspian_summary.csv
|-- caspian_simulation.csv
|-- caspian_comparison.png
|-- README.md
```

Generated outputs may vary depending on which workflows have been run.

## 9. Installation

Use Python 3.10 or later. From the project directory:

```bash
pip install -r requirements.txt
```

The NetCDF files are opened using the h5netcdf engine.

## 10. Run the Application

Start the application from the project directory:

```bash
streamlit run app.py
```

The application opens at the local Streamlit address shown in the terminal. GIS basemaps require an internet connection. Availability, usage limits, attribution requirements and service continuity are controlled by their providers.

## 11. Known Limitations and Uncertainty

1. Temporal coverage is incomplete: only January, April, July and October of 2006 are represented.
2. Wind and wave grid spacing is approximately 0.25 and 0.5 degrees, respectively.
3. Selected ERA5 grid-cell values are not direct beach measurements. The Babolsar wave cell is approximately 32.1 km from the requested coordinate.
4. The breaker-height proxy does not model bathymetric transformation, refraction, shoaling or local surf-zone processes.
5. The configured velocity coefficient is an assumption; local beach slope is unavailable. The shipped C_VEL = 0.015 implies a very flat slope of approximately 0.0007 if interpreted through C_VEL = 20.7 × BEACH_SLOPE. This is not a measured local beach slope.
6. Shore-normal directions have not been established by local shoreline surveys.
7. The CERC-style sediment estimate has not been calibrated or validated against local measurements.
8. RHO = 1000 kg/m3 is a simplifying approximation for the brackish Caspian Sea.
9. The hazard index omits bathymetry, rip-current circulation, tides, beach morphology, swimmer exposure, lifeguard coverage and rescue capacity.
10. No claim of real-time forecasting, incident prediction or public-safety warning performance is made.
11. A nearest valid grid cell does not confirm that a custom coordinate is a beach or safe swimming location.
12. GIS basemap access depends on third-party internet services and their terms and availability.

## 12. Data Attribution

Wind and wave input fields are from ERA5 reanalysis produced by ECMWF and distributed through the Copernicus Climate Change Service Climate Data Store. Retain the applicable dataset attribution and comply with the current licence and acknowledgement requirements.

## 13. Reproducibility and Scientific References

Principal model settings and station assumptions are maintained in caspian_config.py. The calculation workflow is implemented in caspian_engine.py, with the interactive interface organized under pages/.

The project uses simplified relationships associated with established wave and sediment-transport modelling approaches, including CERC-style longshore transport formulations.

A complete publication-ready bibliography, including verified editions, publication details and DOIs where applicable, should be added only after checking the exact references used to select and implement the equations. The software source alone does not provide a complete bibliographic record.

For reproducible research, record the input dataset version and temporal coverage, station or requested coordinates, shore-normal assumption, model configuration, software and dependency versions, generated outputs and analysis date.

## 14. Future Research Development

Potential extensions include continuous longer-period datasets, higher-resolution bathymetry and shoreline geometry, wave shoaling and refraction, measured currents, local field validation, sediment characteristics, beach-profile observations, sensitivity analysis and calibration against appropriate local observations.

These are proposed research directions, not claims of currently implemented or validated functionality.

## Research Use and Safety Notice

CASPIAN MARINE INTELLIGENCE is intended for research, education, exploratory analysis and preliminary screening. It is not an operational coastal monitoring or warning system.

Do not use its outputs as the sole basis for swimming, rescue, engineering design, emergency response or public-safety decisions. Consult authoritative local marine forecasts, official warnings, qualified coastal professionals and on-site safety guidance.
