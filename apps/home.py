import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))  # noqa: E402

import streamlit as st  # noqa: E402

st.set_page_config(page_title="Learn AI", page_icon="🎓", layout="wide")

st.title("🎓 Learn AI — Course Assistant")
st.markdown("Select a subject from the sidebar to get started.")

st.markdown("""
| Assistant | Topics |
|---|---|
| 🗄️ DBMS Assistant | SQL, normalization, transactions, indexing, query optimization |
| 🌐 Networking Assistant | OSI model, TCP/IP, routing, DNS, HTTP, TLS, subnetting |
""")
