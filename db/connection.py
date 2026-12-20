import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parents[1]

# Prioritaskan konfigurasi dari file .env
load_dotenv(ROOT / ".env", override=True)


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()

    if not url:
        try:
            url = st.secrets.get("DATABASE_URL", "")
        except Exception:
            url = ""

    if not url:
        raise RuntimeError(
            "DATABASE_URL tidak ditemukan. Periksa file .env."
        )

    # Gunakan driver psycopg2
    if url.startswith("postgres://"):
        url = url.replace(
            "postgres://",
            "postgresql+psycopg2://",
            1
        )
    elif url.startswith("postgresql://"):
        url = url.replace(
            "postgresql://",
            "postgresql+psycopg2://",
            1
        )

    return url


@st.cache_resource
def get_engine():
    return create_engine(
        _database_url(),
        pool_pre_ping=True,
        connect_args={"sslmode": "require"}
    )
