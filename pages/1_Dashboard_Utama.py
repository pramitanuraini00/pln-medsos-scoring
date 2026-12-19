from html import escape

import plotly.graph_objects as go
import streamlit as st

from db.queries import CATEGORIES
from utils import ui
from utils.export_excel import build_report
from db import queries as q

df = st.session_state.filtered
units = st.session_state.selected_units
valid = df[df.review_status == "valid"]
target_type = st.session_state.get("target_period_type")
target_key = st.session_state.get("target_period_key")
target_map = q.get_target_map(target_type, target_key) if target_type and target_key else {}

left, right = st.columns([1.35, 1])
with left, st.container(border=True, key="card-rank", height=470):
    ui.title("Peringkat Total Skor per Unit", "Berdasarkan skor konten berstatus valid pada periode terpilih")
    rank = valid.groupby("unit").score.sum().reindex(units, fill_value=0).sort_values(ascending=False, kind="stable")
    top = max(rank.max() if len(rank) else 0, 1)
    badge = ["#FFD500", "#D9E2EC", "#F3C99A"]
    html = ""
    for i, (u, s) in enumerate(rank.items()):
        bg = badge[i] if i < 3 else "transparent"
        target = int(target_map.get(u, 0) or 0)
        pct = (100 * int(s) / target) if target else 0
        target_text = f"{pct:.1f}%" if target else "—"
        html += (f'<div class="rank"><em style="background:{bg}">{i + 1}</em><span>{escape(u)}</span>'
                 f'<div class="track"><div class="fill" style="width:{100 * s / top:.1f}%"></div></div>'
                 f'<span class="num">{ui.fmt(s)}</span><span class="num">{target_text}</span></div>')
    st.html(html or "Pilih minimal satu unit.")
    if target_map:
        st.caption("Angka di ujung kanan menunjukkan pencapaian target unit pada periode terpilih.")
    else:
        st.caption("Atur target bulanan atau periode khusus melalui Master & Impor → Bobot skor (TEMP).")
with right, st.container(border=True, key="card-donut", height=470):
    ui.title("Proporsi Kategori Isu", "Distribusi skor valid B.1, B.2, dan B.3")
    cat = valid.groupby("category").score.sum().reindex(CATEGORIES, fill_value=0)
    total = int(cat.sum())
    fig = go.Figure(go.Pie(labels=CATEGORIES, values=cat.values if total else [0, 0, 0], hole=.68, sort=False,
                           textinfo="none", marker=dict(colors=ui.CAT_COLORS, line=dict(color="#fff", width=2))))
    fig.update_layout(height=225, showlegend=False, margin=dict(l=0, r=0, t=5, b=5),
                      annotations=[dict(text=f"TOTAL VALID<br><b>{ui.fmt(total)}</b>", showarrow=False,
                                        font=dict(size=14, color=ui.NAVY))])
    st.plotly_chart(fig, config={"displayModeBar": False})
    if target_map:
        target_total = sum(int(target_map.get(u, 0) or 0) for u in units)
        pct_total = (100 * total / target_total) if target_total else 0
        st.caption(f"Target unit terpilih: {ui.fmt(target_total)} poin · Pencapaian: {pct_total:.1f}%")
    st.html("".join(
        f'<div class="leg"><span><i style="background:{c}"></i>{escape(k)}</span>'
        f'<span>{ui.fmt(v)} ({100 * v / max(total, 1):.1f}%)</span></div>'
        for (k, v), c in zip(cat.items(), ui.CAT_COLORS)))

with st.container(border=True, key="card-platform"):
    ui.title("Komparasi Platform: Instagram vs Facebook", "Perbandingan skor dan jumlah postingan terverifikasi per unit")
    g = valid.groupby(["unit", "platform"]).score.agg(["sum", "count"])
    peak = max(g["sum"].max() if len(g) else 0, 1)
    cards = ""
    for u in units:
        cards += f'<div class="pf"><b>{escape(u)}</b>'
        for p, color in (("Instagram", ui.BLUE), ("Facebook", "#E5A800")):
            s, n = (g.loc[(u, p), "sum"], g.loc[(u, p), "count"]) if (u, p) in g.index else (0, 0)
            cards += (f'<div class="r"><span>{p} · {n} post</span><span>{ui.fmt(s)} poin</span></div>'
                      f'<div class="track"><div class="fill" style="width:{100 * s / peak:.1f}%;background:{color}"></div></div>')
        cards += "</div>"
    st.html(f'<div class="grid3">{cards}</div>')


with st.container(border=True, key="card-target-all-units"):
    ui.title("Pencapaian Target Seluruh Unit", "Realisasi dihitung dari skor konten berstatus valid pada periode terpilih")
    rows = []
    for unit_name in units:
        target_value = int(target_map.get(unit_name, 0) or 0)
        actual_value = int(rank.get(unit_name, 0) or 0)
        achievement = (actual_value / target_value * 100) if target_value else 0
        rows.append({
            "Unit": unit_name,
            "Target skor": target_value,
            "Realisasi skor valid": actual_value,
            "Pencapaian": achievement,
            "Status": "Tercapai" if target_value > 0 and actual_value >= target_value else
                      ("Target belum diatur" if target_value <= 0 else "Belum tercapai")
        })
    target_table = __import__("pandas").DataFrame(rows)
    if len(target_table):
        target_table["Pencapaian"] = target_table["Pencapaian"].map(lambda x: f"{x:.1f}%")
        st.dataframe(target_table, hide_index=True, width="stretch")
    else:
        st.info("Belum ada unit yang dipilih.")

with st.container(border=True, key="card-table"):
    ui.title("Tabel Rekapitulasi Konten", "Filter berdasarkan status, kategori isu, atau kata kunci tautan dan unit")
    a, b, c = st.columns(3)
    status = a.selectbox("Status", ["Semua Status", "valid", "pending", "invalid_link", "wrong_category"], label_visibility="collapsed")
    kat = b.selectbox("Kategori", ["Semua Kategori", *CATEGORIES], label_visibility="collapsed")
    term = c.text_input("Cari", placeholder="Cari unit / URL...", label_visibility="collapsed").strip()
    t = df
    if status != "Semua Status":
        t = t[t.review_status == status]
    if kat != "Semua Kategori":
        t = t[t.category == kat]
    if term:
        t = t[t.unit.str.contains(term, case=False, regex=False) | t.url.str.contains(term, case=False, regex=False)]
    show = t[["publish_date", "unit", "platform", "account_type", "category", "url", "score", "review_status"]].copy()
    show["Target"] = show["unit"].map(target_map).fillna(0).astype(int)
    unit_score_map = rank.to_dict()
    show["Pencapaian %"] = show.apply(lambda r: round(100 * unit_score_map.get(r["unit"], 0) / r["Target"], 2) if r["Target"] else None, axis=1)
    show.columns = ["Tanggal", "Unit", "Platform", "Akun", "Kategori Isu", "Tautan (URL)", "Skor", "Status", "Target", "Pencapaian %"]
    colors = {"valid": "background-color:#DCF5E7;color:#146C3A", "pending": "background-color:#FFF4B8;color:#6B5600"}
    bad = "background-color:#FCE0E1;color:#9B1216"
    st.dataframe(show.style.map(lambda v: colors.get(v, bad), subset=["Status"]), hide_index=True, height=430,
                 column_config={"Tautan (URL)": st.column_config.LinkColumn()})
    safe = show.copy()
    for col in safe.columns:
        safe[col] = safe[col].map(lambda v: "'" + v if isinstance(v, str) and v and v[0] in "=+-@" else v)
    x, y, _ = st.columns([1, 1.3, 3])
    x.download_button("Unduh CSV", safe.to_csv(index=False).encode("utf-8-sig"), "rekap_skoring_medsos.csv",
                      type="primary", width="stretch")
    if len(df):
        y.download_button("Unduh Excel multi-sheet",
                          build_report(df, df.publish_date.min(), df.publish_date.max()),
                          "rekap_skoring_medsos.xlsx", width="stretch")
