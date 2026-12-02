"""Portfolio X-Ray: Streamlit entry point.

Run locally with:  streamlit run app.py
The UI is built in Phase 5. For now this only checks that Streamlit works.
"""

import streamlit as st

st.set_page_config(page_title="Portfolio X-Ray", page_icon="📊", layout="wide")

st.title("📊 Portfolio X-Ray")
st.caption("Mutual Fund Overlap Finder + Portfolio Optimizer")
st.info("🚧 Work in progress. Features are added phase by phase.")
st.warning("Educational tool only. Not financial advice.")
