import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from caspian_engine import calculate_risk
from components.ui import load_styles, render_brand_header, render_research_notice

st.set_page_config(
    page_title="Safety & Risk Intelligence | Caspian Marine Intelligence",
    page_icon="⚠️",
    layout="wide",
)

load_styles()
render_brand_header(
    "SAFETY & RISK INTELLIGENCE",
    "Relative hazard screening, model transparency and environmental indicators."
)
render_research_notice()

result = st.session_state.get("hydro_latest_result")
stored_risk = st.session_state.get("hydro_latest_risk")

st.markdown("### SCREENING FRAMEWORK")
st.markdown(
    "The current model combines three environmental indicators. "
    "The resulting index is an unvalidated relative screening score."
)

weights = pd.DataFrame({
    "Indicator": [
        "Mean absolute longshore velocity",
        "Estimated breaker height",
        "Maximum hourly wind speed",
    ],
    "Weight": [45, 35, 20],
    "Model cap": [0.5, 1.5, 15.0],
    "Unit": ["m/s", "m", "m/s"],
})

st.dataframe(weights, width="stretch", hide_index=True)

st.caption(
    "Component score = min(observed indicator / model cap, 1) × component weight. "
    "Total index = sum of the three component scores."
)

st.markdown("### SCREENING LEVELS")
levels = pd.DataFrame([
    {"Level": "Low", "Index range": "0 to <25"},
    {"Level": "Moderate", "Index range": "25 to <55"},
    {"Level": "High", "Index range": "55 to <80"},
    {"Level": "Severe", "Index range": "80 to 100"},
])
st.dataframe(levels, width="stretch", hide_index=True)

st.divider()
st.markdown("### LATEST ANALYSIS")

if result:
    risk = stored_risk or calculate_risk(result)

    velocity = abs(float(result["mean_abs_velocity_ms"]))
    wave_height = float(result["mean_hb_m"])
    wind_speed = float(result["max_wind_ms"])

    velocity_score = min(velocity / 0.5, 1.0) * 45
    wave_score = min(wave_height / 1.5, 1.0) * 35
    wind_score = min(wind_speed / 15.0, 1.0) * 20

    total_score = velocity_score + wave_score + wind_score

    with st.container(key='risk_latest_metrics'):
        m1, m2, m3 = st.columns(3)
        m1.metric("Relative Hazard Index", f"{risk['risk_pct']}%")
        m2.metric("Screening Level", risk["risk_level"])
        m3.metric("Maximum Hourly Wind", f"{wind_speed:.2f} m/s")

    st.markdown("### CONTRIBUTION ANALYSIS")

    contribution_df = pd.DataFrame({
        "Component": [
            "Longshore current intensity",
            "Wave height",
            "Wind speed",
        ],
        "Score": [
            velocity_score,
            wave_score,
            wind_score,
        ],
        "Maximum": [45, 35, 20],
    })

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=contribution_df["Component"],
        y=contribution_df["Score"],
        name="Component score",
        marker_color=["#38d6e8", "#ffbd59", "#438dff"],
        text=[f"{v:.1f}" for v in contribution_df["Score"]],
        textposition="outside",
    ))
    fig.update_layout(
        template="plotly_dark",
        height=360,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(10,25,41,0.65)",
        yaxis_title="Weighted score points",
        yaxis_range=[0, 50],
        margin={"l": 10, "r": 10, "t": 25, "b": 10},
        showlegend=False,
    )
    st.plotly_chart(fig, width="stretch")

    st.dataframe(
        contribution_df,
        width="stretch",
        hide_index=True,
        column_config={
            "Score": st.column_config.NumberColumn(format="%.2f"),
            "Maximum": st.column_config.NumberColumn(format="%.0f"),
        },
    )

    st.markdown("### ENVIRONMENTAL INDICATORS")
    with st.container(key='risk_environment_metrics'):
        a, b, c = st.columns(3)
        a.metric("Mean Absolute Current", f"{velocity:.4f} m/s")
        b.metric("Estimated Breaker Height", f"{wave_height:.3f} m")
        c.metric("Maximum Hourly Wind", f"{wind_speed:.2f} m/s")

    st.caption(
        f"Analysis location: {result['latitude']:.4f}, "
        f"{result['longitude']:.4f}. "
        f"Wave samples: {result['valid_wave_count']}."
    )

    st.info(
        f"Component scores sum to approximately {total_score:.2f} points. "
        "The displayed risk category is the model's screening classification, "
        "not a calibrated estimate of real-world incident probability."
    )

else:
    st.info(
        "No analysis is available in this session. "
        "Run a simulation in Hydrodynamic Lab to inspect its screening indicators."
    )

st.divider()
st.markdown("### INTERPRETATION & SAFETY LIMITATIONS")

st.markdown(
    "- The index is based on assumed weights and thresholds; it has not been locally calibrated.\n"
    "- No measured rip currents, beach-bar geometry, bathymetry or tide observations are included.\n"
    "- Offshore wave conditions are not validated surf-zone conditions.\n"
    "- Maximum wind speed represents sampled hourly wind, not gust speed.\n"
    "- The model must not be used for swimming decisions, emergency response or public safety warnings."
)

st.caption(
    "CASPIAN MARINE INTELLIGENCE | SAFETY & RISK INTELLIGENCE | RESEARCH EDITION"
)

