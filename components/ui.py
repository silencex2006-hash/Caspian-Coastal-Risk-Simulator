
from pathlib import Path
import streamlit as st

def load_styles():
    css_path = Path(__file__).resolve().parent.parent / 'assets' / 'style.css'
    if css_path.exists():
        css = css_path.read_text(encoding='utf-8')
        st.markdown(f'<style>{css}</style>', unsafe_allow_html=True)

def render_brand_header(section, subtitle):
    st.markdown(
        f'''
        <div style='padding: 8px 0 20px 0;'>
          <div class='cmi-eyebrow'>CASPIAN MARINE INTELLIGENCE / {section}</div>
          <h1 style='margin: 9px 0 5px 0;'>OCEAN COMMAND CENTER</h1>
          <div class='cmi-subtitle'>{subtitle}</div>
        </div>
        ''',
        unsafe_allow_html=True
    )

def render_system_status(label='RESEARCH SYSTEM READY'):
    st.markdown(
        f'''
        <div class='cmi-status'>
          <span class='cmi-status-dot'></span>
          <span>{label}</span>
        </div>
        ''',
        unsafe_allow_html=True
    )

def render_research_notice():
    st.warning(
        'Research screening only. Outputs are not real-time beach safety information, a validated rip-current forecast, or an operational warning.'
    )
