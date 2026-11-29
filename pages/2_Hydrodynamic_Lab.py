import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from caspian_config import STATIONS
from caspian_engine import calculate_point, calculate_risk
from components.ui import load_styles, render_brand_header, render_research_notice

st.set_page_config(
    page_title='Hydrodynamic Lab | Caspian Marine Intelligence',
    page_icon='🌊',
    layout='wide',
)

load_styles()
render_brand_header(
    'HYDRODYNAMIC LAB',
    'Wave climate, longshore dynamics and sediment transport screening.'
)
render_research_notice()

st.markdown('### MODEL CONFIGURATION')
left, right = st.columns([1, 1], gap='large')

with left:
    location_mode = st.radio(
        'Location source',
        ['Predefined station', 'Custom coordinates'],
        horizontal=True,
        key='hydro_location_mode',
    )
    if location_mode == 'Predefined station':
        station_name = st.selectbox(
            'Study station', list(STATIONS.keys()),
            key='hydro_station'
        )
        station_cfg = STATIONS[station_name]
        latitude = float(station_cfg['lat'])
        longitude = float(station_cfg['lon'])
        default_normal = float(station_cfg['shore_normal_deg'])
        st.caption(station_cfg.get('note', ''))
    else:
        latitude = st.number_input(
            'Latitude', 36.0, 39.0, 37.5, 0.01, key='hydro_latitude'
        )
        longitude = st.number_input(
            'Longitude', 48.0, 54.0, 51.0, 0.01, key='hydro_longitude'
        )
        default_normal = 0.0

selection_signature = (
    location_mode,
    station_name if location_mode == 'Predefined station' else None,
)

previous_signature = st.session_state.get('hydro_selection_signature')

if selection_signature != previous_signature:
    st.session_state['hydro_shore_normal'] = float(default_normal)
    st.session_state['hydro_selection_signature'] = selection_signature

with right:
    shore_normal = st.number_input(
        'Shore-normal direction (degrees clockwise from true north)',
        min_value=0.0, max_value=360.0, step=1.0,
        key='hydro_shore_normal',
    )
    st.markdown(
        '<div class="cmi-panel">'
        '<div class="cmi-eyebrow">MODEL INPUT</div>'
        f'<h3>{latitude:.4f}° N / {longitude:.4f}° E</h3>'
        f'<div class="cmi-subtitle">Shore normal: {shore_normal:.1f}°</div>'
        '</div>',
        unsafe_allow_html=True,
    )

run = st.button('RUN HYDRODYNAMIC ANALYSIS', type='primary', width='stretch')

if run:
    try:
        with st.spinner('Processing ERA5 wind and wave samples...'):
            result = calculate_point(latitude, longitude, shore_normal)
            risk = calculate_risk(result)
        st.session_state['hydro_latest_result'] = result
        st.session_state['hydro_latest_risk'] = risk
        st.session_state['hydro_latest_station'] = (
            station_name if location_mode == 'Predefined station' else 'Custom location'
        )
        st.session_state['hydro_latest_metadata'] = {
            'station': st.session_state['hydro_latest_station'],
            'latitude': float(latitude),
            'longitude': float(longitude),
            'shore_normal_deg': float(shore_normal),
        }
        st.session_state['latest_result'] = result
        st.session_state['latest_risk'] = risk
        st.success('Analysis completed successfully.')
    except Exception as exc:
        st.error(f'Analysis failed: {exc}')

result = st.session_state.get('hydro_latest_result')
risk = st.session_state.get('hydro_latest_risk')

current_metadata = {
    'station': station_name if location_mode == 'Predefined station' else 'Custom location',
    'latitude': float(latitude),
    'longitude': float(longitude),
    'shore_normal_deg': float(shore_normal),
}
last_metadata = st.session_state.get('hydro_latest_metadata')

def insert_time_gaps(frame, time_col, value_cols):
    frame = frame.sort_values(time_col).reset_index(drop=True)
    output_rows = []
    previous_time = None
    gap_count = 0

    for _, row in frame.iterrows():
        current_time = row[time_col]

        if previous_time is not None:
            interval = current_time - previous_time
            if interval > pd.Timedelta(hours=9):
                gap_time = previous_time + interval / 2
                gap_row = {time_col: gap_time}
                for column in value_cols:
                    gap_row[column] = float('nan')
                output_rows.append(gap_row)
                gap_count += 1

        output_rows.append(row.to_dict())
        previous_time = current_time

    return pd.DataFrame(output_rows), gap_count

if result and risk:
    st.divider()
    st.markdown('### LAST SUCCESSFUL RUN')

    if last_metadata is None:
        st.warning(
            'Run provenance is unavailable for this saved result. '
            'Run the analysis again to record its exact input settings.'
        )
    else:
        same_inputs = all(
            current_metadata[key] == last_metadata.get(key)
            for key in ['station', 'latitude', 'longitude', 'shore_normal_deg']
        )

        provenance_text = (
            f"**{last_metadata['station']}**  |  "
            f"{last_metadata['latitude']:.4f}° N, "
            f"{last_metadata['longitude']:.4f}° E  |  "
            f"Shore normal: {last_metadata['shore_normal_deg']:.1f}°"
        )
        st.markdown(provenance_text)

        if same_inputs:
            st.success('Displayed results match the current model inputs.')
        else:
            st.warning(
                'The current inputs differ from the last successful run. '
                'Displayed results are from the previous run. Run the analysis '
                'again to update them.'
            )

    st.markdown('### HYDRODYNAMIC PERFORMANCE')
    with st.container(key='hydro_metrics_grid'):
        a, b, c, d = st.columns(4)
        a.metric('Mean Breaker Height', f"{result['mean_hb_m']:.3f} m")
        b.metric('Mean Absolute Current', f"{result['mean_abs_velocity_ms']:.4f} m/s")
        c.metric('P95 Absolute Current', f"{result['p95_abs_velocity_ms']:.4f} m/s")
        d.metric('Mean Wind Speed', f"{result['mean_wind_ms']:.2f} m/s")
    
        e, f, g, h = st.columns(4)
        e.metric('Relative Hazard Index', f"{risk['risk_pct']}%")
        f.metric('Screening Category', risk['risk_level'])
        g.metric('Wave Samples', f"{result['valid_wave_count']}")
        h.metric('Valid Wave Fraction', f"{result['valid_wave_fraction']:.1%}")

    st.markdown('### SEDIMENT TRANSPORT SCREENING')
    q = result['sediment_q_annual_equivalent_m3_yr']
    st.metric('Annual-equivalent Sediment Rate', f'{q:,.0f} m³/yr')
    st.caption(
        'This is an annual-equivalent rate extrapolated from available samples, not a measured annual sediment volume.'
    )

    st.markdown('### ERA5 GRID REPRESENTATIVENESS')
    grid_df = pd.DataFrame([
        {'Dataset': 'Wave', 'Grid latitude': result['wave_cell_lat'],
         'Grid longitude': result['wave_cell_lon'],
         'Distance (km)': result['wave_distance_km']},
        {'Dataset': 'Wind', 'Grid latitude': result['wind_cell_lat'],
         'Grid longitude': result['wind_cell_lon'],
         'Distance (km)': result['wind_distance_km']},
    ])
    st.table(grid_df)

    ts = result['time_series']
    st.divider()
    st.markdown('### TIME-RESOLVED ANALYSIS')
    tab_wave, tab_current, tab_wind = st.tabs(
        ['Wave conditions', 'Longshore current', 'Wind conditions']
    )

    with tab_wave:
        wave_df = pd.DataFrame({
            'Time': pd.to_datetime(ts['time']),
            'Significant wave height (m)': ts['wave_height_m'],
            'Estimated breaker height (m)': ts['breaker_height_m'],
        })
        wave_chart_df, wave_gap_count = insert_time_gaps(
            wave_df,
            'Time',
            ['Significant wave height (m)', 'Estimated breaker height (m)'],
        )
        st.caption(
            f'{wave_gap_count} temporal gaps over 9 hours are shown as breaks, '
            'not interpolated conditions.'
        )
        fig_wave = go.Figure()
        fig_wave.add_trace(go.Scatter(
            x=wave_chart_df['Time'], y=wave_chart_df['Significant wave height (m)'],
            name='Significant wave height', mode='lines',
            line={'color': '#38d6e8', 'width': 2},
        ))
        fig_wave.add_trace(go.Scatter(
            x=wave_chart_df['Time'], y=wave_chart_df['Estimated breaker height (m)'],
            name='Estimated breaker height', mode='lines',
            line={'color': '#ffbd59', 'width': 2},
        ))
        fig_wave.update_layout(
            template='plotly_dark', height=390,
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(10,25,41,0.65)',
            legend={'orientation': 'h', 'y': 1.12},
            margin={'l': 10, 'r': 10, 't': 45, 'b': 10},
            yaxis_title='Height (m)',
        )
        st.plotly_chart(fig_wave, width='stretch')

    with tab_current:
        current_df = pd.DataFrame({
            'Time': pd.to_datetime(ts['time']),
            'Longshore velocity (m/s)': ts['longshore_velocity_ms'],
        })
        current_chart_df, current_gap_count = insert_time_gaps(
            current_df, 'Time', ['Longshore velocity (m/s)']
        )
        st.caption(
            f'{current_gap_count} temporal gaps over 9 hours are shown as breaks, '
            'not interpolated conditions.'
        )
        fig_current = go.Figure()
        fig_current.add_trace(go.Scatter(
            x=current_chart_df['Time'], y=current_chart_df['Longshore velocity (m/s)'],
            mode='lines', name='Longshore velocity',
            line={'color': '#438dff', 'width': 1.8},
            fill='tozeroy', fillcolor='rgba(67,141,255,0.12)',
        ))
        fig_current.add_hline(y=0, line_dash='dot', line_color='#8ca5b8')
        fig_current.update_layout(
            template='plotly_dark', height=390,
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(10,25,41,0.65)',
            margin={'l': 10, 'r': 10, 't': 25, 'b': 10},
            yaxis_title='Velocity (m/s)',
        )
        st.plotly_chart(fig_current, width='stretch')

    with tab_wind:
        wind_df = pd.DataFrame({
            'Time': pd.to_datetime(ts['wind_time']),
            'Wind speed (m/s)': ts['wind_speed_ms'],
        })
        wind_chart_df, wind_gap_count = insert_time_gaps(
            wind_df, 'Time', ['Wind speed (m/s)']
        )
        st.caption(
            f'{wind_gap_count} temporal gaps over 9 hours are shown as breaks, '
            'not interpolated conditions.'
        )
        fig_wind = go.Figure()
        fig_wind.add_trace(go.Scatter(
            x=wind_chart_df['Time'], y=wind_chart_df['Wind speed (m/s)'],
            mode='lines', name='Wind speed',
            line={'color': '#42d6a4', 'width': 1.8},
        ))
        fig_wind.update_layout(
            template='plotly_dark', height=390,
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(10,25,41,0.65)',
            margin={'l': 10, 'r': 10, 't': 25, 'b': 10},
            yaxis_title='Wind speed (m/s)',
        )
        st.plotly_chart(fig_wind, width='stretch')

    st.markdown('### EXPORT ANALYSIS')
    summary = {k: v for k, v in result.items() if k != 'time_series'}
    summary.update(risk)
    st.download_button(
        'DOWNLOAD SUMMARY CSV',
        pd.DataFrame([summary]).to_csv(index=False),
        file_name='caspian_hydrodynamic_summary.csv',
        mime='text/csv',
    )
    wave_export = pd.DataFrame({
        'Time': pd.to_datetime(ts['time']),
        'Significant wave height (m)': ts['wave_height_m'],
        'Estimated breaker height (m)': ts['breaker_height_m'],
        'Wave angle relative to shore normal (degrees)': ts['wave_angle_deg'],
        'Longshore velocity (m/s)': ts['longshore_velocity_ms'],
    })
    wind_export = pd.DataFrame({
        'Time': pd.to_datetime(ts['wind_time']),
        'Wind speed (m/s)': ts['wind_speed_ms'],
    })
    combined = pd.merge(wave_export, wind_export, on='Time', how='outer')
    st.download_button(
        'DOWNLOAD FULL TIME SERIES CSV',
        combined.to_csv(index=False),
        file_name='caspian_hydrodynamic_timeseries.csv',
        mime='text/csv',
    )

    with st.expander('Scientific interpretation and limitations'):
        st.markdown(
            '- Offshore significant wave height is not transformed into a locally validated surf-zone breaker height.  \n'
            '- Longshore current and sediment transport are simplified screening estimates.  \n'
            '- Beach slope and shore-normal assumptions affect the estimates.  \n'
            '- ERA5 samples cover January, April, July and October 2006 only.  \n'
            '- Annual-equivalent sediment rate is not an observed annual volume.'
        )
else:
    st.info('Configure a study location and run the analysis to populate the laboratory.')

st.caption('CASPIAN MARINE INTELLIGENCE  |  HYDRODYNAMIC LAB  |  RESEARCH EDITION')

