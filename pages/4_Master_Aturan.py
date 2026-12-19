import streamlit as st
from sqlalchemy.exc import IntegrityError

from db import queries as q
from utils.import_workbook import read_workbook, read_temp_rules
from utils.token_access import create_token, list_tokens, revoke_token
from utils.scoring_engine import load_rules, save_rules

if st.session_state.user["role"] != "admin_induk":
    st.stop()
units = q.unit_map()
t0, t1, t2, t3 = st.tabs(["Impor kertas kerja", "Bobot skor (TEMP)", "Kata kunci (AGSET)", "Akun pengguna"])


def save(table, df):
    try:
        q.save_table(table, df)
        st.success("Perubahan tersimpan.")
    except IntegrityError:
        st.error("Ada kombinasi yang dobel.")
    except ValueError as e:
        st.error(str(e))


with t1:
    st.caption("Aturan bertingkat dari TEMP. Sistem memilih skor tertinggi yang ambangnya terpenuhi oleh metrik postingan.")
    tier_df = __import__("pandas").DataFrame(load_rules())
    if len(tier_df):
        tier_edit = st.data_editor(tier_df, hide_index=True, num_rows="dynamic", key="temp-tier-rules",
            column_config={"platform": st.column_config.SelectboxColumn(options=[*q.PLATFORMS, "Any"]),
                "account_type": st.column_config.SelectboxColumn(options=q.ACCOUNT_TYPES),
                "content_format": st.column_config.SelectboxColumn(options=["any", "feed", "reels", "short", "video"]),
                "metric": st.column_config.SelectboxColumn(options=["likes", "views", "engagement"]),
                "threshold": st.column_config.NumberColumn(min_value=0, step=100),
                "score": st.column_config.NumberColumn(min_value=0, step=1)})
        if st.button("Simpan aturan TEMP bertingkat", type="primary"):
            save_rules(tier_edit.to_dict("records"))
            st.success("Aturan TEMP tersimpan. Gunakan Hitung ulang skor untuk menerapkan ke konten yang memiliki metrik.")
    st.divider()
    st.caption("Bobot dasar cadangan untuk kombinasi yang tidak tercakup dalam TEMP.")
    ed = st.data_editor(q.get_table(q.scoring_rules), num_rows="dynamic", hide_index=True, key="rules",
        column_config={"id": None,
            "platform": st.column_config.SelectboxColumn(options=q.PLATFORMS, required=True),
            "account_type": st.column_config.SelectboxColumn("jenis akun", options=q.ACCOUNT_TYPES, required=True),
            "category": st.column_config.SelectboxColumn("kategori", options=q.CATEGORIES, required=True),
            "points": st.column_config.NumberColumn("poin", min_value=0, step=1, required=True)})
    a, b = st.columns([1, 5])
    if a.button("Simpan bobot", type="primary"):
        save(q.scoring_rules, ed)
    if b.button("Hitung ulang skor semua konten"):
        st.success(f"{q.recalculate_scores()} konten dihitung ulang.")
    st.divider()
    st.subheader("Target skor per unit")
    target_type = st.radio("Jenis target", ["Bulanan", "Periode khusus"], horizontal=True)
    if target_type == "Bulanan":
        import datetime as dt
        month = st.date_input("Bulan target", dt.date.today().replace(day=1), key="target_month")
        ptype, pkey = "monthly", month.strftime("%Y-%m")
    else:
        a, b_ = st.columns(2)
        start = a.date_input("Tanggal awal target", dt.date.today().replace(day=1), key="target_start")
        end = b_.date_input("Tanggal akhir target", dt.date.today(), key="target_end")
        ptype, pkey = "range", f"{start.isoformat()}:{end.isoformat()}"
    target_map = q.get_target_map(ptype, pkey)
    target_df = __import__("pandas").DataFrame([{"unit": u, "target_score": int(target_map.get(u, 0))} for u in q.UNITS])
    target_edit = st.data_editor(target_df, hide_index=True, key=f"target-editor-{ptype}-{pkey}",
        column_config={"unit": st.column_config.TextColumn(disabled=True),
                       "target_score": st.column_config.NumberColumn("Target skor", min_value=0, step=100)})
    if st.button("Simpan target", type="primary"):
        ids = q.unit_map()
        for row in target_edit.to_dict("records"):
            q.set_target(ids[row["unit"]], ptype, pkey, int(row["target_score"]))
        st.success("Target seluruh unit tersimpan.")
with t2:
    ed = st.data_editor(q.get_table(q.issue_keywords), num_rows="dynamic", hide_index=True, key="kw",
        column_config={"id": None,
            "category": st.column_config.SelectboxColumn("kategori", options=q.CATEGORIES, required=True),
            "keyword": st.column_config.TextColumn("kata kunci", required=True),
            "active": st.column_config.CheckboxColumn("aktif", default=True)})
    if st.button("Simpan kata kunci", type="primary"):
        save(q.issue_keywords, ed)
with t3:
    with st.form("user", clear_on_submit=True):
        name = st.text_input("Username")
        pw = st.text_input("Password (minimal 8 karakter)", type="password")
        role = st.selectbox("Role", ["admin_unit", "admin_induk"])
        unit = st.selectbox("Unit", q.UNITS)
        if st.form_submit_button("Buat atau reset akun"):
            if name.strip() and 8 <= len(pw.encode()) <= 72:
                q.upsert_user(name.strip(), pw, role, unit)
                st.success("Akun tersimpan.")
            else:
                st.error("Isi username dan password 8 sampai 72 karakter.")
    st.divider()
    st.subheader("Link pelaporan umum per unit")
    st.caption("Buat link khusus unit untuk pegawai, anak magang, dan tenaga kontrak. Siapa pun yang memiliki link dapat mengirim konten ke antrean pending.")
    token_unit = st.selectbox("Unit untuk link publik", q.UNITS, key="token_unit")
    token_label = st.text_input("Nama/keterangan link", "Pelapor umum")
    token_days = st.number_input("Masa berlaku (hari)", 1, 3650, 365)
    if st.button("Buat link pelaporan", type="primary"):
        token, expires = create_token(units[token_unit], token_label, token_days)
        st.session_state.generated_public_token = token
        st.success(f"Link token dibuat. Berlaku sampai {expires:%d-%m-%Y}.")
    if st.session_state.get("generated_public_token"):
        st.code("?token=" + st.session_state.generated_public_token)
        st.caption("Tambahkan parameter ini di belakang alamat aplikasi Streamlit yang sudah dipublikasikan. Salin sekarang karena token mentah tidak disimpan.")
    tokens = list_tokens()
    if len(tokens):
        st.dataframe(tokens, hide_index=True)
        revoke_id = st.selectbox("ID token untuk dinonaktifkan", tokens.id.tolist(), key="revoke_token_id")
        if st.button("Nonaktifkan token terpilih"):
            revoke_token(revoke_id)
            st.success("Token dinonaktifkan.")
            st.rerun()
with t0:
    st.write("Di Google Sheets, pilih File > Download > Microsoft Excel (.xlsx). Unggah filenya di sini.")
    f = st.file_uploader("File kertas kerja", type="xlsx")
    if f:
        rows, problems, kw = read_workbook(f)
        temp_rules = read_temp_rules(f)
        a, b, c_ = st.columns(3)
        a.metric("Baris siap impor", len(rows), border=True)
        b.metric("Baris bermasalah", len(problems), border=True)
        c_.metric("Kata kunci AGSET", sum(map(len, kw.values())), border=True)
        st.metric("Aturan tingkatan TEMP terbaca", len(temp_rules))
        if len(rows):
            st.dataframe(rows, hide_index=True, height=280)
            status = st.radio("Status awal", ["pending", "valid"], horizontal=True,
                              help="Pilih valid jika kertas kerja ini sudah diverifikasi.")
            if st.button(f"Impor {len(rows)} baris", type="primary"):
                saved, dup = q.import_rows(rows, status)
                st.success(f"{saved} baris tersimpan. {dup} tautan ganda dilewati. Pilih periode di sidebar untuk melihat hasil.")
        if len(problems):
            with st.expander("Lihat baris bermasalah"):
                st.dataframe(problems, hide_index=True)
        if all(kw.values()):
            with st.expander("Lihat kata kunci dari AGSET kolom I, J, K"):
                st.json(kw)
            if st.button("Ganti kata kunci dengan isi AGSET"):
                q.replace_keywords(kw)
                st.success("Kata kunci diperbarui.")
        if temp_rules and st.button("Perbarui aturan tingkatan TEMP"):
            save_rules(temp_rules)
            st.success("Aturan TEMP diperbarui. Jalankan hitung ulang skor untuk menerapkan ke konten yang memiliki metrik.")
