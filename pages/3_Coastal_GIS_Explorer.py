import sys
from pathlib import Path

import folium
import pandas as pd
import streamlit as st
from folium.plugins import Fullscreen, MeasureControl, MousePosition
from streamlit_folium import st_folium

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from caspian_config import STATIONS
from caspian_engine import calculate_point, calculate_risk
from components.ui import load_styles, render_brand_header, render_research_notice

st.set_page_config(
    page_title="Coastal GIS Explorer | Caspian Marine Intelligence",
    page_icon="🗺️",
    layout="wide",
)

load_styles()

st.markdown("""
<style>
.gis-banner {
    background: linear-gradient(120deg, #102b43, #0b1c30 65%, #10394a);
    border: 1px solid rgba(56,214,232,.24);
    border-radius: 15px;
    padding: 18px 22px;
    margin: 8px 0 18px 0;
}
.gis-kicker {
    color: #38d6e8;
    font: 500 11px 'DM Mono', monospace;
    letter-spacing: 2px;
}
.gis-heading {
    color: #e8f2f8;
    font-size: 22px;
    font-weight: 750;
    margin-top: 5px;
}
.gis-sub {
    color: #91aabd;
    font-size: 13px;
    margin-top: 5px;
}
.gis-stat {
    background: linear-gradient(145deg,#10243a,#0c1b2c);
    border: 1px solid rgba(111,168,198,.16);
    border-radius: 11px;
    padding: 13px 15px;
}
.gis-stat-label {
    color: #8ca5b8;
    font: 11px 'DM Mono', monospace;
    letter-spacing: 1px;
}
.gis-stat-value {
    color: #38d6e8;
    font-size: 20px;
    font-weight: 700;
    margin-top: 5px;
}

/* Responsive GIS result metrics */
div[data-testid='stHorizontalBlock']:has(> div [data-testid='stMetric']) {
    display: grid !important;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
}
div[data-testid='stHorizontalBlock']:has(> div [data-testid='stMetric']) > div {
    width: auto !important;
    min-width: 0 !important;
    flex: unset !important;
}
div[data-testid='stMetric'] {
    min-width: 0 !important;
    width: 100% !important;
    padding: 10px 9px !important;
    overflow: hidden !important;
    box-sizing: border-box !important;
}
div[data-testid='stMetricLabel'],
div[data-testid='stMetricLabel'] > div {
    font-size: 0.72rem !important;
    line-height: 1.3 !important;
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: clip !important;
    overflow-wrap: anywhere !important;
}
div[data-testid='stMetricValue'],
div[data-testid='stMetricValue'] > div {
    font-size: clamp(0.95rem, 2vw, 1.35rem) !important;
    line-height: 1.25 !important;
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: clip !important;
    overflow-wrap: anywhere !important;
}
@media (max-width: 900px) {
    div[data-testid='stHorizontalBlock']:has(> div [data-testid='stMetric']) {
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 8px;
    }
    div[data-testid='stMetric'] {
        padding: 9px 7px !important;
    }
    div[data-testid='stMetricLabel'],
    div[data-testid='stMetricLabel'] > div {
        font-size: 0.66rem !important;
    }
    div[data-testid='stMetricValue'],
    div[data-testid='stMetricValue'] > div {
        font-size: 0.95rem !important;
    }
}
</style>
""", unsafe_allow_html=True)

render_brand_header(
    "COASTAL GIS EXPLORER",
    "Satellite geospatial intelligence and ERA5 spatial inspection."
)
render_research_notice()

st.markdown("""
<div class="gis-banner">
  <div class="gis-kicker">GEOSPATIAL INTELLIGENCE / LIVE MAP VIEW</div>
  <div class="gis-heading">Caspian Coastal Observation Map</div>
  <div class="gis-sub">Satellite imagery · Research stations · Atmospheric and wave grid references</div>
</div>
""", unsafe_allow_html=True)

result = st.session_state.get("hydro_latest_result")

station_rows = []
for name, cfg in STATIONS.items():
    station_rows.append({
        "Station": name.replace("_", " "),
        "Latitude": float(cfg["lat"]),
        "Longitude": float(cfg["lon"]),
        "Shore normal": float(cfg["shore_normal_deg"]),
        "Layer": "Study station",
    })
station_df = pd.DataFrame(station_rows)

control_left, control_right = st.columns([1.2, 1])

with control_left:
    st.markdown("### MAP LAYER CONTROL")
    show_stations = st.checkbox("Study stations", value=True, key="gis_stations")
    show_wave = st.checkbox("ERA5 wave grid cell", value=True, key="gis_wave")
    show_wind = st.checkbox("ERA5 wind grid cell", value=True, key="gis_wind")
    show_requested = st.checkbox(
        "Latest analyzed coordinate", value=True, key="gis_requested"
    )

with control_right:
    st.markdown("### MAP DISPLAY")
    map_style = st.selectbox(
        "Basemap",
        ["Satellite imagery", "Ocean", "Dark nautical", "Terrain"],
        index=0,
        key="gis_basemap",
    )
    show_labels = st.checkbox("Show station labels", value=True, key="gis_labels")

basemaps = {
    "Satellite imagery": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        "name": "Esri World Imagery",
        "attribution": "Tiles © Esri — Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community",
    },
    "Ocean": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Base/MapServer/tile/{z}/{y}/{x}",
        "name": "Esri Ocean Basemap",
        "attribution": "Tiles © Esri",
    },
    "Dark nautical": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        "name": "Esri Dark Gray Canvas",
        "attribution": "Tiles © Esri",
    },
    "Terrain": {
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
        "name": "Esri World Topographic Map",
        "attribution": "Tiles © Esri",
    },
}

st.session_state.setdefault("gis_selected_lat", 37.25)
st.session_state.setdefault("gis_selected_lon", 51.80)
st.session_state.setdefault("gis_click_signature", None)

m = folium.Map(
    location=[37.25, 51.8],
    zoom_start=7,
    tiles=None,
    control_scale=True,
    prefer_canvas=True,
)

selected_basemap = basemaps[map_style]

folium.TileLayer(
    tiles=selected_basemap["url"],
    attr=selected_basemap["attribution"],
    name=selected_basemap["name"],
    overlay=False,
    control=False,
    show=True,
    max_zoom=19,
).add_to(m)

for style_name, config in basemaps.items():
    if style_name == map_style:
        continue
    folium.TileLayer(
        tiles=config["url"],
        attr=config["attribution"],
        name=config["name"],
        overlay=False,
        control=True,
        show=False,
        max_zoom=19,
    ).add_to(m)

station_layer = folium.FeatureGroup(name="Study stations", show=show_stations)
wave_layer = folium.FeatureGroup(name="ERA5 wave grid", show=show_wave)
wind_layer = folium.FeatureGroup(name="ERA5 wind grid", show=show_wind)
requested_layer = folium.FeatureGroup(
    name="Requested coordinate", show=show_requested
)
selected_point_layer = folium.FeatureGroup(
    name="Selected map point", show=True
)

selected_signature = st.session_state.get("gis_click_signature")
if selected_signature is not None:
    selected_latitude = float(st.session_state["gis_selected_lat"])
    selected_longitude = float(st.session_state["gis_selected_lon"])

    folium.CircleMarker(
        location=[selected_latitude, selected_longitude],
        radius=12,
        color="#ffffff",
        weight=3,
        fill=True,
        fill_color="#00e5ff",
        fill_opacity=1.0,
        tooltip=(
            f"SELECTED ANALYSIS POINT | "
            f"{selected_latitude:.5f}, {selected_longitude:.5f}"
        ),
        popup=(
            f"<b>Selected analysis point</b><br>"
            f"Latitude: {selected_latitude:.5f}<br>"
            f"Longitude: {selected_longitude:.5f}"
        ),
    ).add_to(selected_point_layer)

    folium.CircleMarker(
        location=[selected_latitude, selected_longitude],
        radius=22,
        color="#00e5ff",
        weight=2,
        fill=False,
        opacity=0.85,
    ).add_to(selected_point_layer)

for row in station_rows:
    if show_stations:
        popup_html = f"""
        <div style="font-family:Arial;min-width:190px">
          <b style="color:#087f9b">{row['Station']}</b><br>
          Latitude: {row['Latitude']:.4f}<br>
          Longitude: {row['Longitude']:.4f}<br>
          Shore normal: {row['Shore normal']:.1f}°
        </div>
        """
        folium.CircleMarker(
            location=[row["Latitude"], row["Longitude"]],
            radius=8,
            color="#d7fbff",
            weight=2,
            fill=True,
            fill_color="#38d6e8",
            fill_opacity=0.95,
            tooltip=row["Station"],
            popup=folium.Popup(popup_html, max_width=260),
        ).add_to(station_layer)

        if show_labels:
            folium.Marker(
                [row["Latitude"], row["Longitude"]],
                icon=folium.DivIcon(
                    html=(
                        '<div style="font-size:10px;font-weight:700;'
                        'color:#ffffff;text-shadow:1px 1px 3px #00131f;'
                        'white-space:nowrap;margin-left:10px">'
                        + row["Station"] +
                        '</div>'
                    )
                ),
            ).add_to(station_layer)

if result and show_wave:
    folium.CircleMarker(
        [float(result["wave_cell_lat"]), float(result["wave_cell_lon"])],
        radius=9,
        color="#ffffff",
        weight=2,
        fill=True,
        fill_color="#ffbd59",
        fill_opacity=0.95,
        tooltip="ERA5 wave grid cell",
        popup=(
            f"Wave grid cell<br>"
            f"Latitude: {result['wave_cell_lat']:.4f}<br>"
            f"Longitude: {result['wave_cell_lon']:.4f}<br>"
            f"Distance: {result['wave_distance_km']:.2f} km<br>"
            f"Resolution: 0.50°"
        ),
    ).add_to(wave_layer)

if result and show_wind:
    folium.CircleMarker(
        [float(result["wind_cell_lat"]), float(result["wind_cell_lon"])],
        radius=9,
        color="#ffffff",
        weight=2,
        fill=True,
        fill_color="#438dff",
        fill_opacity=0.95,
        tooltip="ERA5 wind grid cell",
        popup=(
            f"Wind grid cell<br>"
            f"Latitude: {result['wind_cell_lat']:.4f}<br>"
            f"Longitude: {result['wind_cell_lon']:.4f}<br>"
            f"Distance: {result['wind_distance_km']:.2f} km<br>"
            f"Resolution: 0.25°"
        ),
    ).add_to(wind_layer)

if result and show_requested:
    folium.Marker(
        [float(result["latitude"]), float(result["longitude"])],
        tooltip="Latest analyzed coordinate",
        popup=(
            f"Requested coordinate<br>"
            f"Latitude: {result['latitude']:.5f}<br>"
            f"Longitude: {result['longitude']:.5f}"
        ),
        icon=folium.Icon(color="red", icon="crosshairs", prefix="fa"),
    ).add_to(requested_layer)

for feature_layer in [
    station_layer,
    wave_layer,
    wind_layer,
    requested_layer,
    selected_point_layer,
]:
    feature_layer.add_to(m)

Fullscreen(
    position="topleft",
    title="Enter fullscreen",
    title_cancel="Exit fullscreen",
    force_separate_button=True,
).add_to(m)

MeasureControl(
    position="topleft",
    primary_length_unit="kilometers",
    secondary_length_unit="meters",
    primary_area_unit="sqkilometers",
).add_to(m)

MousePosition(
    position="bottomleft",
    separator=" | ",
    prefix="Coordinates",
    num_digits=5,
).add_to(m)

folium.LayerControl(position="topright", collapsed=False).add_to(m)

st.markdown("### SATELLITE MAP")
st.caption(
    "Select a basemap and toggle geographic layers using the map controls. "
    "Click markers to inspect their coordinates and metadata."
)

map_state = st_folium(
    m,
    height=610,
    use_container_width=True,
    returned_objects=["last_object_clicked", "last_clicked"],
    key="caspian_satellite_gis_map",
)

# Interactive coordinate selection from a direct map click.
if "gis_selected_lat" not in st.session_state:
    st.session_state["gis_selected_lat"] = 37.25
if "gis_selected_lon" not in st.session_state:
    st.session_state["gis_selected_lon"] = 51.80
if "gis_click_signature" not in st.session_state:
    st.session_state["gis_click_signature"] = None

if map_state and map_state.get("last_clicked"):
    clicked = map_state["last_clicked"]
    click_lat = clicked.get("lat")
    click_lon = clicked.get("lng")

    if click_lat is not None and click_lon is not None:
        signature = (round(float(click_lat), 6), round(float(click_lon), 6))

        if signature != st.session_state["gis_click_signature"]:
            st.session_state["gis_selected_lat"] = float(click_lat)
            st.session_state["gis_selected_lon"] = float(click_lon)

            st.session_state["gis_analysis_lat"] = float(click_lat)
            st.session_state["gis_analysis_lon"] = float(click_lon)

            st.session_state["gis_click_signature"] = signature
            st.rerun()

st.divider()
st.markdown("### POINT-BASED COASTAL INTELLIGENCE")
st.caption(
    "Click anywhere on the map to select a coordinate, define the local "
    "shore-normal direction, and run the ERA5-based screening analysis."
)

point_left, point_right = st.columns([1, 1])

with point_left:
    st.markdown("#### SELECTED COORDINATE")
    selected_lat = st.number_input(
        "Latitude",
        min_value=-90.0,
        max_value=90.0,
        value=float(st.session_state["gis_selected_lat"]),
        step=0.01,
        format="%.5f",
        key="gis_analysis_lat",
    )
    selected_lon = st.number_input(
        "Longitude",
        min_value=-180.0,
        max_value=180.0,
        value=float(st.session_state["gis_selected_lon"]),
        step=0.01,
        format="%.5f",
        key="gis_analysis_lon",
    )

with point_right:
    st.markdown("#### SHORELINE CONFIGURATION")
    station_options = ["Custom direction"] + list(STATIONS.keys())
    shore_source = st.selectbox(
        "Shore-normal reference",
        station_options,
        help=(
            "Choose a study station to reuse its configured shore-normal "
            "direction, or select Custom direction and enter an assumption."
        ),
        key="gis_shore_reference",
    )

    if shore_source == "Custom direction":
        shore_normal = st.number_input(
            "Shore-normal direction (degrees clockwise from true north)",
            min_value=0.0,
            max_value=360.0,
            value=0.0,
            step=1.0,
            key="gis_custom_shore_normal",
        )
    else:
        shore_normal = float(STATIONS[shore_source]["shore_normal_deg"])
        st.metric("Configured shore-normal direction", f"{shore_normal:.1f}°")
        st.caption(
            "This reuses the selected station's direction as an assumption; "
            "it does not establish the local shoreline orientation."
        )

st.caption(
    "The selected direction is a model input. For arbitrary coordinates, "
    "use a locally verified shoreline orientation whenever available."
)

if st.button(
    "ANALYZE SELECTED POINT",
    type="primary",
    use_container_width=True,
    key="gis_run_point_analysis",
):
    try:
        with st.spinner("Running ERA5 point analysis..."):
            point_result = calculate_point(
                float(selected_lat),
                float(selected_lon),
                float(shore_normal),
            )
            point_risk = calculate_risk(point_result)

        st.session_state["gis_point_result"] = point_result
        st.session_state["gis_point_risk"] = point_risk
        st.session_state["gis_point_error"] = None

    except Exception as error:
        st.session_state["gis_point_result"] = None
        st.session_state["gis_point_risk"] = None
        st.session_state["gis_point_error"] = str(error)

if st.session_state.get("gis_point_error"):
    st.error(
        "Point analysis could not be completed: "
        + st.session_state["gis_point_error"]
    )

point_result = st.session_state.get("gis_point_result")
point_risk = st.session_state.get("gis_point_risk")

if point_result and point_risk:
    st.markdown("#### ANALYSIS RESULTS")

    risk_color = {
        "Low": "🟢",
        "Moderate": "🟡",
        "High": "🟠",
        "Severe": "🔴",
    }.get(point_risk["risk_level"], "⚪")

    st.markdown(
        f"**Screening category:** {risk_color} {point_risk['risk_level']}"
    )

    metric_cols = st.columns(2)
    metrics = [
        ("Hazard Index", f"{point_risk['risk_pct']:.1f}%"),
        ("Breaker Height", f"{point_result['mean_hb_m']:.3f} m"),
        ("Mean |Current|", f"{point_result['mean_abs_velocity_ms']:.3f} m/s"),
        ("P95 |Current|", f"{point_result['p95_abs_velocity_ms']:.3f} m/s"),
        ("Mean Wind", f"{point_result['mean_wind_ms']:.2f} m/s"),
        ("Max Hourly Wind", f"{point_result['max_wind_ms']:.2f} m/s"),
        ("Wave Samples", str(point_result["valid_wave_count"])),
        ("Wave Coverage", f"{point_result['valid_wave_fraction'] * 100:.1f}%"),
    ]

    for index, (label, value) in enumerate(metrics):
        with metric_cols[index % 2]:
            st.metric(label, value)

    st.markdown("#### ERA5 GRID REPRESENTATIVENESS")
    spatial_df = pd.DataFrame([
        {
            "Dataset": "Wave",
            "Grid latitude": point_result["wave_cell_lat"],
            "Grid longitude": point_result["wave_cell_lon"],
            "Distance (km)": point_result["wave_distance_km"],
            "Resolution": "0.50°",
        },
        {
            "Dataset": "Wind",
            "Grid latitude": point_result["wind_cell_lat"],
            "Grid longitude": point_result["wind_cell_lon"],
            "Distance (km)": point_result["wind_distance_km"],
            "Resolution": "0.25°",
        },
    ])
    st.dataframe(spatial_df, width="stretch", hide_index=True)

    st.metric(
        "Annual-equivalent sediment transport",
        f"{point_result['sediment_q_annual_equivalent_m3_yr']:,.0f} m³/yr",
    )

    st.caption(
        f"Analyzed coordinate: {point_result['latitude']:.5f}, "
        f"{point_result['longitude']:.5f} | "
        f"Shore normal: {point_result['shore_normal_deg']:.1f}°"
    )

    st.warning(
        "Research screening only. The relative hazard index is unvalidated "
        "and is not a probability of drowning or a real-time safety forecast. "
        "Sediment transport is an annual-equivalent rate from the sampled "
        "period, not an observed annual volume."
    )
else:
    st.info(
        "No point analysis is available yet. Click the map, review the "
        "coordinates and shore-normal assumption, then run the analysis."
    )

st.caption(
    "Satellite basemap: Esri World Imagery. Imagery availability, date and "
    "resolution vary by location. Basemap imagery is not bathymetric data."
)

st.divider()
st.markdown("### STUDY STATION REGISTER")
st.dataframe(
    station_df,
    width="stretch",
    hide_index=True,
    column_config={
        "Latitude": st.column_config.NumberColumn(format="%.4f°"),
        "Longitude": st.column_config.NumberColumn(format="%.4f°"),
        "Shore normal": st.column_config.NumberColumn(format="%.1f°"),
    },
)

st.markdown("### ERA5 SPATIAL REPRESENTATIVENESS")

if point_result:
    spatial_df = pd.DataFrame([
        {
            "Dataset": "Wave",
            "Grid latitude": point_result["wave_cell_lat"],
            "Grid longitude": point_result["wave_cell_lon"],
            "Distance from request (km)": point_result["wave_distance_km"],
            "Grid resolution": "0.50°",
        },
        {
            "Dataset": "Wind",
            "Grid latitude": point_result["wind_cell_lat"],
            "Grid longitude": point_result["wind_cell_lon"],
            "Distance from request (km)": point_result["wind_distance_km"],
            "Grid resolution": "0.25°",
        },
    ])
    st.dataframe(spatial_df, width="stretch", hide_index=True)
    st.metric(
        "Analyzed coordinate",
        f"{point_result['latitude']:.5f}, {point_result['longitude']:.5f}",
    )
else:
    st.info(
        "Run a point analysis above to display the ERA5 grid cells "
        "and their distances from the selected coordinate."
    )

st.divider()
st.markdown("### GEOSPATIAL DATA NOTES")
st.markdown(
    "- Station coordinates are study locations, not verified public beach access points.\n"
    "- ERA5 wave and wind grids have different spatial resolutions.\n"
    "- Nearest-grid distance does not establish local surf-zone representativeness.\n"
    "- Satellite imagery is a visual basemap, not a bathymetry or shoreline survey.\n"
    "- No surveyed coastal boundary or bathymetric dataset is currently included."
)

st.caption(
    "CASPIAN MARINE INTELLIGENCE | COASTAL GIS EXPLORER | RESEARCH EDITION"
)
