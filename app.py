from pathlib import Path
import streamlit as st

from components.ui import load_styles

PROJECT_DIR = Path(__file__).resolve().parent

st.set_page_config(
    page_title="CASPIAN MARINE INTELLIGENCE",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded",
)

load_styles()

with st.sidebar:
    st.markdown(
        """
        <div style="padding: 12px 4px 20px 4px;">
            <div class="cmi-eyebrow">MARINE INTELLIGENCE SYSTEM</div>
            <div style="font-size: 1.15rem; font-weight: 800; margin-top: 8px;">
                CASPIAN
            </div>
            <div style="color: #38d6e8; font-size: 0.82rem; letter-spacing: 0.12em;">
                OCEAN COMMAND CENTER
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

pages = {
    "OPERATIONS": [
        st.Page(
            str(PROJECT_DIR / "pages" / "1_Mission_Control.py"),
            title="Mission Control",
            icon="🧭",
            default=True,
        ),
        st.Page(
            str(PROJECT_DIR / "pages" / "2_Hydrodynamic_Lab.py"),
            title="Hydrodynamic Lab",
            icon="🌊",
        ),
        st.Page(
            str(PROJECT_DIR / "pages" / "3_Coastal_GIS_Explorer.py"),
            title="Coastal GIS Explorer",
            icon="🗺️",
        ),
    ],
    "RESEARCH": [
        st.Page(
            str(PROJECT_DIR / "pages" / "6_Methodology.py"),
            title="Methodology",
            icon="📐",
        ),
    ],
    "INTELLIGENCE": [
        st.Page(
            str(PROJECT_DIR / "pages" / "4_Safety_Risk_Intelligence.py"),
            title="Safety & Risk Intelligence",
            icon="⚠️",
        ),
        st.Page(
            str(PROJECT_DIR / "pages" / "5_Data_Research_Center.py"),
            title="Data & Research Center",
            icon="📊",
        ),
    ],
}

navigation = st.navigation(pages, position="sidebar", expanded=True)
navigation.run()
