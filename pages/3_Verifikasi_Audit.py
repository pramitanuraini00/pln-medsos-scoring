import time
from datetime import date

import streamlit as st

from db import queries as q
from utils.url_validator import audit_keywords, check_link

user = st.session_state.user
role = user["role"]
if role not in ("admin_induk", "admin_unit"):
    st.error("Anda tidak memiliki akses verifikasi.")
    st.stop()

is_center_admin = role == "admin_induk"
own_unit_id = user.get("unit_id")
own_unit_name = user.get("unit_name")
review, checker = st.tabs(["Kurasi konten", "Bulk link checker"])
units = q.unit_map()
STAT = ["pending", "valid", "invalid_link", "wrong_category"]

with review:
    c1, c2 = st.columns(2)
    if is_center_admin:
        unit = c1.selectbox("Unit", ["Semua", *units])
        selected_unit_id = units.get(unit)
    else:
        c1.text_input("Unit", value=own_unit_name or "-", disabled=True)
        selected_unit_id = own_unit_id
        unit = own_unit_name or "unit-saya"
    stats = c2.multiselect("Status", STAT, ["pending"])
    df = q.get_posts(unit_id=selected_unit_id, status=stats or None)
    view = df[["id", "unit", "publish_date", "platform", "title", "url", "likes", "comments", "views",
               "metric_source", "link_status", "audit_result", "category", "review_status", "review_note"]].reset_index(drop=True)
    view["review_note"] = view["review_note"].fillna("")
    edited = st.data_editor(view, hide_index=True, key=f"rv-{unit}-{stats}",
        disabled=["id", "unit", "publish_date", "platform", "title", "url", "likes", "comments", "views",
                  "metric_source", "link_status", "audit_result"],
        column_config={"url": st.column_config.LinkColumn("tautan"),
            "category": st.column_config.SelectboxColumn("kategori", options=q.CATEGORIES, required=True),
            "review_status": st.column_config.SelectboxColumn("status", options=STAT, required=True),
            "review_note": st.column_config.TextColumn("catatan revisi")})
    if not view.empty:
        selected_id = st.selectbox("ID konten untuk tarik ulang metrik", df.id.tolist(), key="refresh_post_id")
        if st.button("Tarik ulang metrik otomatis"):
            row = df[df.id == selected_id].iloc[0]
            res = check_link(row.url, date(2000, 1, 1), date.today(), row.publish_date)
            q.save_check(int(selected_id), res, audit_keywords(f"{row.title} {res.get('caption','')}", row.category, q.keywords_by_category()))
            st.success(f"Pemeriksaan selesai: {res.get('status')} · sumber {res.get('source')}")
            st.rerun()
        with st.expander("Input metrik manual jika platform membatasi pembacaan otomatis"):
            ma, mb, mc = st.columns(3)
            manual_likes = ma.number_input("Likes", min_value=0, value=0, key="manual_likes")
            manual_comments = mb.number_input("Komentar", min_value=0, value=0, key="manual_comments")
            manual_views = mc.number_input("Views", min_value=0, value=0, key="manual_views")
            if st.button("Simpan metrik manual", key="save_manual_metrics"):
                row = df[df.id == selected_id].iloc[0]
                res = {"status": "aktif", "likes": int(manual_likes) if manual_likes else None,
                       "comments": int(manual_comments) if manual_comments else None,
                       "views": int(manual_views) if manual_views else None,
                       "source": "manual_admin", "content_format": row.get("content_format", ""),
                       "raw": {"entered_by": st.session_state.user["username"]}}
                q.save_check(int(selected_id), res, "Metrik dimasukkan manual oleh admin karena pembacaan otomatis terbatas.")
                st.success("Metrik manual tersimpan dan skor dihitung ulang jika ambang TEMP terpenuhi.")
                st.rerun()
            history = q.get_metric_history(int(selected_id))
            if len(history):
                st.caption("Riwayat metrik dan sumber pemeriksaan")
                st.dataframe(history, hide_index=True)
    if st.button("Simpan keputusan", type="primary", disabled=view.empty):
        n = 0
        for old, new in zip(view.to_dict("records"), edited.to_dict("records")):
            keys = ("category", "review_status", "review_note")
            if any(old[k] != new[k] for k in keys):
                q.review_post(
                    int(new["id"]), new["review_status"], new["category"], new["review_note"],
                    allowed_unit_id=None if is_center_admin else own_unit_id
                )
                n += 1
        st.success(f"{n} konten diperbarui.")

with checker:
    c1, c2, c3 = st.columns(3)
    start = c1.date_input("Awal periode laporan", date(2026, 1, 1))
    end = c2.date_input("Akhir periode laporan", date.today())
    limit = c3.number_input("Maksimal tautan per proses", 1, 2000, 100)
    target = q.get_posts(
        unit_id=None if is_center_admin else own_unit_id,
        status=["pending", "valid"]
    ).sort_values("checked_at", na_position="first").head(int(limit))
    st.write(f"{len(target)} tautan siap dicek untuk "
             f"{'seluruh unit' if is_center_admin else own_unit_name}. "
             "Sistem mendahulukan tautan yang belum pernah dicek.")
    if st.button("Jalankan pengecekan", type="primary", disabled=target.empty):
        bar, kw = st.progress(0.0), q.keywords_by_category()
        for i, r in enumerate(target.itertuples(), 1):
            res = check_link(r.url, start, end, r.publish_date)
            audit = audit_keywords(f"{r.title} {res['caption']}", r.category, kw)
            q.save_check(int(r.id), res, audit)
            bar.progress(i / len(target), text=f"{i}/{len(target)} {res['status']}")
            time.sleep(1.5)
        st.success("Selesai. Lihat kolom link_status dan audit_result di tab Kurasi.")
