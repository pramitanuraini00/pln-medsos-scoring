from datetime import date

import pandas as pd
import streamlit as st

from db import queries as q
from utils.oembed import fetch_metrics
from utils.url_validator import detect_platform, normalize_url

user = st.session_state.user
units = q.unit_map()
if user["role"] in ("admin_induk", "admin_unit"):
    unit_name = st.selectbox("Unit", list(units), index=list(units).index(user["unit_name"]) if user["role"] == "admin_unit" else 0,
                             disabled=user["role"] == "admin_unit")
else:
    unit_name = user["unit_name"]
    st.info(f"Unit pelaporan terkunci: {unit_name}")
unit_id = units[unit_name]

if user["role"] == "kontributor":
    one, mine = st.tabs(["Input laporan", "Riwayat laporan unit"])
    bulk = None
else:
    one, bulk, mine = st.tabs(["Input tunggal", "Unggah CSV", "Data unit"])

with one:
    st.caption("Tempel tautan postingan. Sistem akan mencoba membaca judul, akun, dan metrik publik secara otomatis.")
    url = st.text_input("Tempel URL postingan", key="quick_url").strip()
    platform = detect_platform(url) if url else None
    metrics = st.session_state.get("quick_metrics", {})
    if url and not platform:
        st.error("Tautan bukan dari Instagram, Facebook, Threads, X, TikTok, atau YouTube.")
    elif url:
        st.info(f"Platform terdeteksi: {platform}")
        if q.url_exists(url):
            st.info("Laporan untuk tautan ini sudah tercatat. Periksa tab Riwayat laporan unit untuk melihat status verifikasinya.")
        elif st.session_state.get("quick_metrics_url") != normalize_url(url):
            with st.spinner("Membaca metadata dan metrik publik secara otomatis..."):
                metrics = fetch_metrics(url, platform)
                st.session_state.quick_metrics = metrics
                st.session_state.quick_metrics_url = normalize_url(url)
                if metrics.get("title"):
                    st.session_state.quick_title = metrics["title"]
                if metrics.get("account_name"):
                    st.session_state.quick_account = metrics["account_name"]
            st.rerun()
        elif st.button("Coba baca ulang metrik", key="fetch_quick_again"):
            with st.spinner("Memperbarui metrik..."):
                metrics = fetch_metrics(url, platform)
                st.session_state.quick_metrics = metrics
                st.session_state.quick_metrics_url = normalize_url(url)
                if metrics.get("title"):
                    st.session_state.quick_title = metrics["title"]
                if metrics.get("account_name"):
                    st.session_state.quick_account = metrics["account_name"]
            st.rerun()
    if metrics and st.session_state.get("quick_metrics_url") == normalize_url(url) if url else False:
        st.caption(f"Status pembacaan: {metrics.get('status', 'belum dicek')} · Sumber: {metrics.get('source', '-')}")
        a, b, c = st.columns(3)
        a.metric("Likes", metrics.get("likes") if metrics.get("likes") is not None else "Tidak tersedia")
        b.metric("Komentar", metrics.get("comments") if metrics.get("comments") is not None else "Tidak tersedia")
        c.metric("Views", metrics.get("views") if metrics.get("views") is not None else "Tidak tersedia")
        if metrics.get("detail"):
            st.caption(metrics["detail"])
    c1, c2 = st.columns(2)
    category = c1.selectbox("Kategori", q.CATEGORIES)
    acct_type = c2.selectbox("Jenis akun", q.ACCOUNT_TYPES)
    suggested_title = metrics.get("title") or ""
    suggested_account = metrics.get("account_name") or ""
    account = c1.text_input("Username / nama akun", value=suggested_account, key="quick_account")
    pub = c2.date_input("Waktu publish", date.today(), max_value=date.today(), key="quick_date")
    title = st.text_area("Judul pemberitaan / caption", value=suggested_title, key="quick_title")
    reporter = st.text_input("Nama pelapor (opsional)", value="", key="quick_reporter")
    valid_url = bool(url and platform and not q.url_exists(url))
    if st.button("Simpan", type="primary", disabled=not valid_url):
        try:
            current_metrics = metrics if st.session_state.get("quick_metrics_url") == normalize_url(url) else {}
            pts = q.add_post(unit_id, category, pub, title.strip() or f"Konten {platform}", url,
                             account.strip() or "Tidak terdeteksi", acct_type,
                             reporter=reporter or user.get("username", "Pelapor umum"), metrics=current_metrics)
            st.success(f"Tersimpan dan masuk antrean verifikasi. Skor sementara: {pts} poin.")
            st.session_state.pop("quick_metrics", None)
            st.session_state.pop("quick_metrics_url", None)
            st.rerun()
        except ValueError as e:
            st.error(str(e))

if bulk is not None:
    with bulk:
        cols = ["Kategori", "Waktu Publish", "Judul Pemberitaan", "Link Pemberitaan", "Username", "Jenis Akun"]
        sample = pd.DataFrame([[q.CATEGORIES[1], "19/06/2026", "PLN Clean Energy Day",
                                "https://www.instagram.com/p/CONTOH123/", "plns2jb", "Medsos Unit"]], columns=cols)
        st.download_button("Unduh template CSV", sample.to_csv(index=False), "template.csv")
        f = st.file_uploader("File CSV. Format tanggal DD/MM/YYYY.", type="csv")
        if f:
            df = pd.read_csv(f, dtype=str, sep=None, engine="python", encoding="utf-8-sig").fillna("")
            df.columns = df.columns.str.strip()
            missing = [c for c in cols if c not in df.columns]
            if missing:
                st.error("Kolom tidak ditemukan: " + ", ".join(missing))
            else:
                seen, notes = set(), []
                for r in df.to_dict("records"):
                    link = r["Link Pemberitaan"].strip()
                    if not detect_platform(link): notes.append("domain tidak valid")
                    elif q.url_exists(link) or normalize_url(link) in seen: notes.append("duplikat")
                    elif pd.isna(pd.to_datetime(r["Waktu Publish"], dayfirst=True, errors="coerce")): notes.append("tanggal tidak valid")
                    else:
                        seen.add(normalize_url(link)); notes.append("siap")
                df.insert(0, "Hasil cek", notes)
                st.dataframe(df, hide_index=True)
                ready = df[df["Hasil cek"] == "siap"]
                if st.button(f"Simpan {len(ready)} baris", type="primary", disabled=ready.empty):
                    saved, errors = 0, []
                    for i, r in ready.iterrows():
                        try:
                            q.add_post(unit_id, r["Kategori"].strip(), pd.to_datetime(r["Waktu Publish"], dayfirst=True).date(),
                                r["Judul Pemberitaan"], r["Link Pemberitaan"], r["Username"], r["Jenis Akun"].strip(),
                                reporter=user["username"])
                            saved += 1
                        except ValueError as e: errors.append(f"Baris {i + 2}: {e}")
                    st.success(f"{saved} baris tersimpan.")
                    for e in errors: st.error(e)

if mine is not None:
    with mine:
        d = q.get_posts(unit_id=unit_id)
        st.subheader("Riwayat laporan unit")
        st.caption("Semua laporan yang dikirim melalui tautan unit ini. Status diperbarui setelah admin melakukan verifikasi.")
        if d.empty:
            st.info("Belum ada laporan untuk unit ini.")
        else:
            history = d[["publish_date", "platform", "category", "title", "url", "score", "review_status", "review_note"]].copy()
            history.columns = ["Tanggal publikasi", "Platform", "Kategori", "Judul/caption", "Tautan", "Skor", "Status verifikasi", "Keterangan admin"]
            history["Status verifikasi"] = history["Status verifikasi"].map({
                "pending": "Menunggu verifikasi", "valid": "Valid", "invalid_link": "Link tidak valid",
                "wrong_category": "Kategori tidak sesuai"
            }).fillna(history["Status verifikasi"])
            st.dataframe(history, hide_index=True, width="stretch",
                         column_config={"Tautan": st.column_config.LinkColumn("Tautan")})
