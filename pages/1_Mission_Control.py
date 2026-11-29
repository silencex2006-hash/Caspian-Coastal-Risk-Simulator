import sys
from pathlib import Path

import pandas as pd
import folium
from streamlit_folium import st_folium
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from caspian_config import STATIONS
from components.ui import (
    load_styles,
    render_brand_header,
    render_system_status,
    render_research_notice,
)

st.set_page_config(
    page_title='Mission Control | Caspian Marine Intelligence',
    page_icon='🌊',
    layout='wide',
)

load_styles()
render_brand_header(
    'MISSION CONTROL',
    'Central operational overview of the Caspian coastal research environment.'
)
render_system_status()
st.markdown(
    "<section class='mission-hero'>"
    "<div class='mission-hero-top'>MISSION BRIEFING / RESEARCH ENVIRONMENT</div>"
    "<div class='mission-hero-main'>"
    "<div class='mission-hero-copy'>"
    "<div class='mission-hero-title'>Caspian Coastal Intelligence</div>"
    "<div class='mission-hero-description'>A regional overview of atmospheric forcing, wave conditions and coastal research stations across the Caspian Sea.</div>"
    "</div>"
    "<div class='mission-hero-status'><span class='mission-live-dot'></span> RESEARCH ENVIRONMENT ACTIVE</div>"
    "</div>"
    "<div class='mission-hero-meta'>"
    "<div><span>DATA PERIOD</span><strong>JAN — OCT 2006</strong></div>"
    "<div><span>AVAILABLE SAMPLES</span><strong>492 TIMESTEPS</strong></div>"
    "<div><span>STUDY REGION</span><strong>CASPIAN SEA</strong></div>"
    "</div>"
    "</section>",
    unsafe_allow_html=True,
)
st.write('')

render_research_notice()

st.markdown('### SYSTEM OVERVIEW')
with st.container(key='mission-kpi-layout'):
    c1, c2, c3, c4 = st.columns(4)
    kpi_items = [
        ('NETWORK', str(len(STATIONS)), 'Configured study stations', 'cyan'),
        ('ERA5 TIMESTEPS', '492', 'Available historical samples', 'blue'),
        ('WIND RESOLUTION', '0.25°', 'Atmospheric forcing grid', 'green'),
        ('WAVE RESOLUTION', '0.50°', 'Wave forcing grid', 'amber'),
    ]
    for column, item in zip((c1, c2, c3, c4), kpi_items):
        label, value, detail, accent = item
        with column:
            st.markdown(
                f"<div class='mission-kpi mission-kpi-{accent}'>"
                f"<div class='mission-kpi-label'>{label}</div>"
                f"<div class='mission-kpi-value'>{value}</div>"
                f"<div class='mission-kpi-detail'>{detail}</div>"
                "</div>",
                unsafe_allow_html=True,
            )
st.caption(
    'Historical dataset: 01 Jan – 31 Oct 2006. Available samples represent January, April, July and October only.'
)

st.divider()
with st.container(key='mission-study-layout'):
    left, right = st.columns([1.05, 1.4], gap='large')

    with left:
        st.markdown('### STUDY NETWORK')
        st.caption('FOUR REFERENCE LOCATIONS  /  CASPIAN COASTAL STUDY')
        station_rows = []
        for name, cfg in STATIONS.items():
            station_rows.append({
                'Station': name.replace('_', ' '),
                'Latitude': cfg['lat'],
                'Longitude': cfg['lon'],
                'Shore Normal': cfg['shore_normal_deg'],
                'Site Note': cfg.get('note', ''),
            })
        stations_df = pd.DataFrame(station_rows)
        st.markdown("<div class='mission-station-list'>", unsafe_allow_html=True)
        for _, station in stations_df.iterrows():
            station_name = str(station['Station'])
            station_lat = float(station['Latitude'])
            station_lon = float(station['Longitude'])
            station_normal = float(station['Shore Normal'])
            st.markdown(
                f"<div class='mission-station-row'>"
                f"<div class='mission-station-name'>{station_name}</div>"
                f"<div class='mission-station-coords'>"
                f"LAT {station_lat:.3f}°  /  LON {station_lon:.3f}°"
                f"</div>"
                f"<div class='mission-station-normal'>SHORE NORMAL  {station_normal:.1f}°</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
        st.markdown('</div>', unsafe_allow_html=True)

    with right:
        st.markdown('### CASPIAN STUDY AREA')
        st.caption('SATELLITE IMAGERY / CASPIAN COASTAL STATION NETWORK')
        m = folium.Map(
            location=[37.2, 51.8],
            zoom_start=5,
            tiles=None,
            control_scale=True,
            prefer_canvas=True,
        )
        folium.TileLayer(
            tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            attr='Tiles © Esri — Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community',
            name='Esri World Imagery',
            overlay=False,
            control=True,
        ).add_to(m)

        station_bounds = []
        for _, row in stations_df.iterrows():
            lat = float(row['Latitude'])
            lon = float(row['Longitude'])
            station_name = str(row['Station'])
            station_bounds.append([lat, lon])
            folium.CircleMarker(
                location=[lat, lon],
                radius=12,
                color='#38d6e8',
                weight=2,
                fill=True,
                fill_color='#38d6e8',
                fill_opacity=0.20,
                tooltip=station_name,
            ).add_to(m)
            folium.CircleMarker(
                location=[lat, lon],
                radius=5,
                color='#ffffff',
                weight=2,
                fill=True,
                fill_color='#00e5ff',
                fill_opacity=1.0,
                tooltip=station_name,
                popup=folium.Popup(
                    f'<b>{station_name}</b><br>Latitude: {lat:.3f}<br>Longitude: {lon:.3f}',
                    max_width=240,
                ),
            ).add_to(m)

        folium.LayerControl(position='topright', collapsed=True).add_to(m)
        if station_bounds:
            m.fit_bounds(station_bounds, padding=(35, 35))
        st_folium(
            m,
            height=420,
            use_container_width=True,
            returned_objects=[],
            key='mission_control_station_map',
        )
        st.caption('Tap a station marker for its name and coordinates. Station locations are not verified beach access points.')


st.divider()
st.markdown('### LATEST SIMULATION')
result = st.session_state.get('latest_result')
risk = st.session_state.get('latest_risk')

if result and risk:
    risk_level = str(risk['risk_level']).upper()
    risk_class = risk_level.lower().replace(' ', '-')
    st.markdown(
        f"<div class='mission-result-panel mission-risk-{risk_class}'>"
        f"<div class='mission-result-heading'>"
        f"<div><div class='mission-result-eyebrow'>LATEST MODEL OUTPUT</div>"
        f"<div class='mission-result-title'>Point screening assessment</div></div>"
        f"<div class='mission-risk-pill'>{risk_level}</div>"
        f"</div>"
        f"<div class='mission-result-grid'>"
        f"<div class='mission-risk-primary'><span>RELATIVE HAZARD INDEX</span>"
        f"<strong>{risk['risk_pct']}<small>%</small></strong>"
        f"<em>Uncalibrated screening score</em></div>"
        f"<div class='mission-result-stat'><span>MEAN BREAKER HEIGHT</span>"
        f"<strong>{result['mean_hb_m']:.3f} m</strong></div>"
        f"<div class='mission-result-stat'><span>MEAN ABSOLUTE CURRENT</span>"
        f"<strong>{result['mean_abs_velocity_ms']:.4f} m/s</strong></div>"
        f"</div></div>",
        unsafe_allow_html=True,
    )
    st.caption(
        f"Last run location: {result['latitude']:.4f}, {result['longitude']:.4f}. "
        'Run a new simulation from the main application to refresh these results.'
    )
else:
    st.markdown(
        "<div class='mission-empty-state'>"
        "<div class='mission-empty-icon'>◎</div>"
        "<div class='mission-empty-title'>Awaiting simulation output</div>"
        "<div class='mission-empty-copy'>Run a hydrodynamic simulation to populate this operational summary.</div>"
        "</div>",
        unsafe_allow_html=True,
    )

st.divider()
st.markdown('### DATA & MODEL CONTEXT')
d1, d2 = st.columns(2, gap='large')
with d1:
    with st.container(border=True):
        st.markdown('**ATMOSPHERIC FORCING**')
        st.markdown(
            '- ERA5 10 m wind components  \n'
            '- Spatial resolution: **0.25°**  \n'
            '- Hourly wind speed is not gust speed'
        )
        st.caption('WIND FIELD / REANALYSIS INPUT')
with d2:
    with st.container(border=True):
        st.markdown('**WAVE FORCING**')
        st.markdown(
            '- ERA5 significant wave height and direction  \n'
            '- Spatial resolution: **0.50°**  \n'
            '- Offshore values are not locally validated surf-zone conditions'
        )
        st.caption('WAVE FIELD / REANALYSIS INPUT')

st.caption('CASPIAN MARINE INTELLIGENCE  |  OCEAN COMMAND CENTER  |  RESEARCH EDITION')

