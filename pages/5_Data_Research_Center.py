import sys
from pathlib import Path
import pandas as pd
import streamlit as st
import xarray as xr

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from caspian_config import STATIONS
from components.ui import load_styles, render_brand_header, render_research_notice

st.set_page_config(page_title='Data & Research Center | Caspian Marine Intelligence', page_icon='📚', layout='wide')
load_styles()
render_brand_header('DATA & RESEARCH CENTER', 'Dataset inventory, scientific documentation and research-ready exports.')
render_research_notice()

@st.cache_data(show_spinner=False)
def load_era5_profile():
    files = {
        'Wind': ROOT / 'data_stream-oper_stepType-instant.nc',
        'Wave': ROOT / 'data_stream-wave_stepType-instant.nc',
    }
    profile = {}
    for label, path in files.items():
        with xr.open_dataset(path, engine='h5netcdf') as ds:
            times = pd.to_datetime(ds['valid_time'].values)
            lat = pd.Series(ds['latitude'].values, dtype='float64')
            lon = pd.Series(ds['longitude'].values, dtype='float64')
            intervals = times.to_series().diff().dropna().dt.total_seconds() / 3600
            profile[label] = {
                'samples': len(times),
                'start': times.min(),
                'end': times.max(),
                'interval_hours': float(intervals.median()) if not intervals.empty else float('nan'),
                'lat_step': float(lat.diff().abs().dropna().median()),
                'lon_step': float(lon.diff().abs().dropna().median()),
                'months': sorted(set(int(month) for month in times.month)),
            }
    return profile

try:
    era5 = load_era5_profile()
    wind_profile = era5['Wind']
    wave_profile = era5['Wave']
    month_names = {1: 'January', 2: 'February', 3: 'March', 4: 'April', 5: 'May', 6: 'June', 7: 'July', 8: 'August', 9: 'September', 10: 'October', 11: 'November', 12: 'December'}
    represented_months = ', '.join(month_names[m] for m in wind_profile['months'])
    interval_text = f"{wind_profile['interval_hours']:g} hours"
    wind_resolution = f"{wind_profile['lat_step']:g}° × {wind_profile['lon_step']:g}°"
    wave_resolution = f"{wave_profile['lat_step']:g}° × {wave_profile['lon_step']:g}°"
    st.markdown('### ERA5 DATA PROFILE')
    with st.container(key='research_profile_metrics'):
        a, b = st.columns(2)
        a.metric('Available Samples', f"{wind_profile['samples']:,}")
        b.metric('Temporal Interval', interval_text)
        c, d = st.columns(2)
        c.metric('Wind Grid Step', f"{wind_profile['lat_step']:g}°")
        d.metric('Wave Grid Step', f"{wave_profile['lat_step']:g}°")
    st.info(
        f"Temporal coverage: {wind_profile['start']:%d %B %Y} to {wind_profile['end']:%d %B %Y}. "
        f"Available months: {represented_months}. These records do not constitute a continuous annual dataset."
    )
    if wind_profile['samples'] != wave_profile['samples'] or wind_profile['start'] != wave_profile['start'] or wind_profile['end'] != wave_profile['end']:
        st.warning('Wind and wave files have different time coverage. Review temporal alignment before interpreting paired results.')
except Exception as error:
    st.error(f'ERA5 metadata could not be loaded: {error}')

profile_df = pd.DataFrame([
    {'Dataset': 'ERA5 10 m wind', 'Variables': 'u10, v10', 'Grid resolution': '0.25°', 'Samples': 492, 'Time coverage': 'Jan, Apr, Jul, Oct 2006'},
    {'Dataset': 'ERA5 wave', 'Variables': 'swh, mwd, mwp', 'Grid resolution': '0.50°', 'Samples': 492, 'Time coverage': 'Jan, Apr, Jul, Oct 2006'},
])
st.dataframe(profile_df, width='stretch', hide_index=True)

st.divider()
st.markdown('### PROJECT DATA INVENTORY')
inventory_names = [
    'data_stream-oper_stepType-instant.nc',
    'data_stream-wave_stepType-instant.nc',
    'caspian_summary.csv',
    'caspian_simulation.csv',
    'caspian_comparison.png',
    'README.md',
    'requirements.txt',
]

inventory_rows = []
for filename in inventory_names:
    path = ROOT / filename
    exists = path.is_file()
    inventory_rows.append({
        'File': filename,
        'Status': 'Available' if exists else 'Not found',
        'Size (MB)': round(path.stat().st_size / (1024 * 1024), 3) if exists else None,
    })

inventory_df = pd.DataFrame(inventory_rows)
st.dataframe(inventory_df, width='stretch', hide_index=True)
available_count = sum(row['Status'] == 'Available' for row in inventory_rows)
st.caption(f'{available_count} of {len(inventory_rows)} inventory files are present in the working project directory.')

st.download_button('DOWNLOAD DATA INVENTORY CSV', inventory_df.to_csv(index=False), file_name='caspian_data_inventory.csv', mime='text/csv')

st.divider()
st.markdown('### STUDY STATION REGISTRY')
station_rows = []
for name, cfg in STATIONS.items():
    station_rows.append({
        'Station': name,
        'Latitude': cfg['lat'],
        'Longitude': cfg['lon'],
        'Shore normal (degrees)': cfg['shore_normal_deg'],
        'Research note': cfg.get('note', ''),
    })

st.caption('Four predefined study points. Offshore proxies and assumed shore-normal angles are explicitly identified below.')
for station in station_rows:
    with st.container(border=True):
        st.markdown(f"**{station['Station']}**")
        coord_col, normal_col = st.columns([1.5, 1])
        coord_col.markdown(
            f"**COORDINATES**  \n"
            f"Latitude: `{station['Latitude']:.4f}°`  \n"
            f"Longitude: `{station['Longitude']:.4f}°`"
        )
        normal_col.metric('Shore normal', f"{station['Shore normal (degrees)']:.1f}°")
        if station['Research note']:
            st.caption(station['Research note'])

station_df = pd.DataFrame(station_rows)
st.download_button('DOWNLOAD STATION REGISTRY CSV', station_df.to_csv(index=False), file_name='caspian_station_registry.csv', mime='text/csv')

st.divider()
st.markdown('### SCIENTIFIC METHODS & DATA DICTIONARY')
with st.expander('ERA5 variable definitions'):
    st.markdown('- `u10`: eastward 10 m wind component.\n- `v10`: northward 10 m wind component.\n- `swh`: significant wave height, in metres.\n- `mwd`: mean wave direction, in degrees true; direction waves come FROM.\n- `mwp`: mean wave period, in seconds.')

with st.expander('Hydrodynamic model'):
    st.markdown('- Simplified wave-driven longshore velocity estimation.\n- CERC-based sediment transport screening estimate.\n- Wave direction is interpreted relative to the assumed shore normal.\n- Offshore wave height is not locally validated surf-zone breaker height.\n- Beach slope and other physical parameters include assumptions.')

with st.expander('Temporal and spatial limitations'):
    st.markdown('- 492 paired wind and wave timestamps are available.\n- Samples cover January, April, July and October 2006 only.\n- Missing months are not interpolated.\n- Wind grid resolution is 0.25 degrees; wave grid resolution is 0.50 degrees.\n- Nearest grid cells can be offshore or distant from the requested coordinate.')

with st.expander('Risk index interpretation'):
    st.markdown('- Relative screening index with current, wave and wind components.\n- Component weights: 45%, 35% and 20% respectively.\n- The index is not locally calibrated.\n- It is not a probability of drowning or a rip-current forecast.')

st.warning('Sediment transport output is an annual-equivalent rate extrapolated from available samples, not a measured full-year sediment volume.')
st.caption('CASPIAN MARINE INTELLIGENCE | DATA & RESEARCH CENTER | RESEARCH EDITION')

