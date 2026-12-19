import os
from pathlib import Path

import streamlit as st
from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parents[1]


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", "")
    if not url:
        try:
            url = st.secrets.get("DATABASE_URL", "")
        except FileNotFoundError:
            url = ""
    if not url:
        return f"sqlite:///{ROOT / 'data.db'}"
    return url.replace("postgres://", "postgresql://", 1)


@st.cache_resource
def get_engine():
    return create_engine(_database_url(), pool_pre_ping=True)
