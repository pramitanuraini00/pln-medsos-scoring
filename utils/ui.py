"""Tema dan komponen tampilan bernuansa PLN."""
from html import escape

import streamlit as st

NAVY, BLUE, CYAN, YELLOW, RED = "#0B2F55", "#0B5CAB", "#00A2E9", "#FFD500", "#E31E24"
CAT_COLORS = [NAVY, CYAN, "#E5A800"]

CSS = f"""
<style>
.stApp {{background: linear-gradient(160deg, #E3F2FD 0%, #F6FAFE 55%, #FFFBE3 100%);}}
[data-testid="stSidebar"] {{border-right: 4px solid {YELLOW};}}
.block-container {{padding-top: 2.2rem; max-width: 1280px;}}
[class*="st-key-card"] {{background: #fff; box-shadow: 0 2px 10px rgba(11,47,85,.06);}}
.hero {{background: linear-gradient(110deg, {NAVY}, {BLUE} 65%, {CYAN}); color:#fff;
  border-radius:16px; padding:20px 24px; border-bottom:5px solid {YELLOW};}}
.hero small {{background:rgba(255,255,255,.16); padding:3px 10px; border-radius:99px; font-weight:600;}}
.hero h1 {{color:#fff; font-size:1.65rem; padding:8px 0 2px; margin:0;}}
.hero p {{margin:0; opacity:.88; font-size:.88rem;}}
.kpi {{background:#fff; border:1px solid #D6E7F5; border-top:4px solid var(--a); border-radius:14px;
  padding:14px 16px; min-height:124px; box-shadow:0 2px 10px rgba(11,47,85,.06);}}
.kpi .l {{font-size:.7rem; font-weight:700; letter-spacing:.05em; color:#47698C;}}
.kpi .v {{font-size:1.55rem; font-weight:750; color:{NAVY}; line-height:1.25; margin:6px 0 3px;}}
.kpi .s {{font-size:.73rem; color:#5B7895;}}
.brand {{display:flex; gap:10px; align-items:center; margin-bottom:6px;}}
.brand i {{background:{YELLOW}; color:{RED}; border-radius:10px; font-style:normal; font-size:1.3rem;
  width:40px; height:40px; display:flex; align-items:center; justify-content:center;}}
.brand b {{color:{NAVY}; display:block; line-height:1.2;}}
.brand span {{color:{BLUE}; font-size:.7rem; font-weight:700; letter-spacing:.06em;}}
.ct {{font-weight:700; color:{NAVY}; font-size:1.02rem;}}
.cs {{color:#5B7895; font-size:.76rem; margin-bottom:10px;}}
.rank {{display:grid; grid-template-columns:28px 145px 1fr 48px 78px; gap:8px; align-items:center; margin:13px 0;
  font-size:.75rem; font-weight:650; color:{NAVY};}}
.rank em {{font-style:normal; text-align:center; border-radius:99px; padding:2px 0; font-size:.68rem;}}
.track {{background:#EAF3FB; border-radius:99px; height:14px; overflow:hidden;}}
.fill {{height:100%; border-radius:99px; background:linear-gradient(90deg, {CYAN}, {BLUE});}}
.num {{text-align:right;}}
.leg {{display:flex; justify-content:space-between; border:1px solid #E2EEF8; border-radius:10px;
  padding:7px 10px; margin-top:7px; font-size:.75rem; color:{NAVY}; font-weight:600;}}
.leg i {{display:inline-block; width:9px; height:9px; border-radius:99px; margin-right:7px;}}
.grid3 {{display:grid; grid-template-columns:repeat(auto-fit, minmax(230px, 1fr)); gap:10px;}}
.pf {{border:1px solid #D6E7F5; border-radius:12px; padding:10px 12px; background:#FBFDFF;}}
.pf b {{font-size:.75rem; color:{NAVY};}}
.pf .r {{display:flex; justify-content:space-between; font-size:.7rem; color:#47698C; margin:7px 0 3px;}}
.pf .track {{height:8px;}}
.rule {{display:flex; justify-content:space-between; font-size:.75rem; padding:6px 0;
  border-bottom:1px solid #E2EEF8; color:{NAVY};}}
</style>
"""


def inject():
    st.html(CSS)


def fmt(n):
    return f"{int(n):,}".replace(",", ".")


def kpi(col, label, value, sub, accent):
    col.html(f'<div class="kpi" style="--a:{accent}"><div class="l">{escape(label)}</div>'
             f'<div class="v">{escape(str(value))}</div><div class="s">{escape(sub)}</div></div>')


def title(text, sub):
    st.html(f'<div class="ct">{escape(text)}</div><div class="cs">{escape(sub)}</div>')
