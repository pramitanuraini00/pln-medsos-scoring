from datetime import date
import runpy
from pathlib import Path
import base64
from io import BytesIO

import pandas as pd
import streamlit as st

from db import queries as q
from utils import ui
from utils.token_access import resolve_token
from utils.scoring_engine import load_rules

st.set_page_config(page_title="Skoring Medsos PLN UID S2JB", page_icon="⚡", layout="wide")
ROOT = Path(__file__).resolve().parent
PLN_LOGO_DATA = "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"
MONTHS = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
          "September", "Oktober", "November", "Desember"]


@st.cache_resource
def _init():
    q.init_schema()


_init()
ui.inject()


def login():
    _, mid, _ = st.columns([1, 1.2, 1])
    with mid:
        st.html('<div class="hero"><small>PLN UID S2JB</small><h1>⚡ Skoring Media Sosial</h1>'
                '<p>Masuk untuk memantau dan melaporkan konten unit.</p></div>')
        with st.form("login"):
            u = st.text_input("Username")
            p = st.text_input("Password", type="password")
            if st.form_submit_button("Masuk", type="primary", width="stretch"):
                user = q.authenticate(u.strip(), p)
                if user:
                    st.session_state.user = user
                    st.rerun()
                st.error("Username atau password salah.")


user = st.session_state.get("user")
token = st.query_params.get("token", "")
if token:
    contributor = resolve_token(token)
    if contributor:
        user = {"username": contributor["label"], "role": "kontributor",
                "unit_id": contributor["unit_id"], "unit_name": contributor["unit_name"]}
        st.session_state.user = user
        st.session_state.contributor_token = token
    else:
        st.error("Link pelaporan tidak valid, sudah dinonaktifkan, atau kedaluwarsa.")
        st.stop()
elif not user:
    login()
    st.stop()

if user["role"] == "kontributor":
    contributor = resolve_token(st.session_state.get("contributor_token", ""))
    if not contributor:
        st.session_state.pop("user", None)
        st.session_state.pop("contributor_token", None)
        st.error("Akses pelaporan sudah dinonaktifkan atau kedaluwarsa. Minta link baru kepada admin unit.")
        st.stop()
    user["unit_id"] = contributor["unit_id"]
    user["unit_name"] = contributor["unit_name"]

admin = user["role"] == "admin_induk"
can_review = user["role"] in ("admin_induk", "admin_unit")
all_posts = q.get_posts(unit_id=user.get("unit_id") if user["role"] != "admin_induk" else None)
months_from_posts = {(d.year, d.month) for d in all_posts.publish_date}
months_from_targets = set()
monthly_targets = q.get_targets("monthly")
if len(monthly_targets):
    for key in monthly_targets.period_key:
        try:
            yy, mm = str(key).split("-")[:2]
            months_from_targets.add((int(yy), int(mm)))
        except (ValueError, TypeError):
            pass
months = sorted(months_from_posts | months_from_targets, reverse=True)


def month_label(m):
    if m is None: return "Semua periode"
    if m == "custom": return "Periode khusus"
    return f"{MONTHS[m[1] - 1]} {m[0]}"


def set_units(value):
    for u in q.UNITS:
        st.session_state[f"unit-{u}"] = value


with st.sidebar:
    brand_col1, brand_col2 = st.columns([0.85, 3.15], vertical_alignment="center")
    # Logo disematkan langsung agar tidak bergantung pada folder assets saat instalasi.
    brand_col1.image(BytesIO(base64.b64decode(PLN_LOGO_DATA)), width=58)
    brand_col2.markdown("**PLN UID S2JB**  \nSkoring Medsos")
    with st.container(border=True, key="card-role"):
        st.caption("PERAN PENGGUNA")
        st.write(user["username"])
        if admin:
            st.caption("Akses penuh: input, kurasi, ekspor, dan master aturan.")
        elif user["role"] == "kontributor":
            st.caption(f"Pelapor umum · hanya input untuk {user['unit_name']}")
        else:
            st.caption(f"Admin unit: {user['unit_name']}")
    period = st.selectbox("Periode laporan", [None, *months, "custom"] if user["role"] != "kontributor" else [None], format_func=month_label)
    custom_start = custom_end = None
    if period == "custom":
        ca, cb = st.columns(2)
        custom_start = ca.date_input("Mulai", date(2026, 1, 1), key="custom_start")
        custom_end = cb.date_input("Sampai", date.today(), key="custom_end")
    with st.container(border=True, key="card-units"):
        st.caption("FILTER UNIT")
        a, b = st.columns(2)
        a.button("Semua", on_click=set_units, args=(True,), width="stretch")
        b.button("Reset", on_click=set_units, args=(False,), width="stretch")
        with st.container(height=230, border=False):
            selected = []
            for u in q.UNITS:
                if user["role"] != "admin_induk" and u != user["unit_name"]:
                    continue
                st.session_state.setdefault(f"unit-{u}", True)
                if st.checkbox(u, key=f"unit-{u}"):
                    selected.append(u)
    with st.container(border=True, key="card-rules"):
        st.caption("ATURAN SKOR TEMP")
        st.write(f"{len(load_rules())} ambang penilaian aktif")
        st.caption("Skor dipilih otomatis berdasarkan platform, jenis akun, format, dan metrik yang terbaca.")
    if st.button("Keluar", width="stretch"):
        if user["role"] == "kontributor":
            st.query_params.clear()
        st.session_state.clear()
        st.rerun()

df = all_posts[all_posts.unit.isin(selected)]
if isinstance(period, tuple):
    df = df[df.publish_date.map(lambda d: (d.year, d.month) == period)]
elif period == "custom" and custom_start and custom_end:
    df = df[(df.publish_date >= custom_start) & (df.publish_date <= custom_end)]

ui_label = month_label(period)
st.html(f'<div class="hero"><small>Kertas Kerja Skoring Medsos PLN UID S2JB · {ui_label}</small>'
        '<h1>Dashboard Monitoring &amp; Skoring Media Sosial</h1>'
        '<p>Pemantauan capaian konten lintas UP3, UP2D S2JB, dan Kantor Induk secara terpusat.</p></div>')

valid = df[df.review_status == "valid"]
rank = valid.groupby("unit").score.sum().reindex(selected, fill_value=0).sort_values(ascending=False)
has_top = len(rank) and rank.iloc[0] > 0
k = st.columns(4)
ui.kpi(k[0], "TOTAL SKOR VALID", ui.fmt(valid.score.sum()), "Akumulasi poin konten terverifikasi", ui.BLUE)
ui.kpi(k[1], "KONTEN TERVERIFIKASI", ui.fmt(len(valid)), "Disetujui admin berwenang", ui.CYAN)
ui.kpi(k[2], "MENUNGGU VERIFIKASI", ui.fmt((df.review_status == "pending").sum()), "Dalam antrean kurasi", ui.YELLOW)
ui.kpi(k[3], "UNIT SKOR TERTINGGI", rank.index[0] if has_top else "-",
       f"{ui.fmt(rank.iloc[0])} poin valid" if has_top else "Belum ada skor", ui.RED)

views = {"Input Konten Unit": "2_Input_Konten.py"} if user["role"] == "kontributor" else {
    "Ringkasan & Peringkat": "1_Dashboard_Utama.py", "Input Konten Unit": "2_Input_Konten.py"}
if can_review:
    views["Antrean Verifikasi"] = "3_Verifikasi_Audit.py"
if admin:
    views["Master & Impor"] = "4_Master_Aturan.py"
view = st.segmented_control("Menu", list(views), default=next(iter(views)), required=True,
                            label_visibility="collapsed", width="stretch", key="view")
st.session_state.filtered = df
st.session_state.selected_units = selected
st.session_state.period_label = ui_label
st.session_state.target_period_type = ("monthly" if isinstance(period, tuple) else "range" if period == "custom" else None)
st.session_state.target_period_key = (f"{period[0]:04d}-{period[1]:02d}" if isinstance(period, tuple) else
    f"{custom_start.isoformat()}:{custom_end.isoformat()}" if period == "custom" and custom_start and custom_end else None)
runpy.run_path(str(ROOT / "pages" / views[view]))
