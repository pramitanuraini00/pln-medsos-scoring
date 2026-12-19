# PLN Skoring Medsos. Revisi final

## Perubahan
1. Logo PLN tampil pada sidebar.
2. Pengguna umum yang membuka tautan token dapat membuka Dashboard Ringkasan & Peringkat.
3. Dashboard pengguna umum menampilkan seluruh unit, bukan hanya unit yang terikat pada token.
4. Dashboard menampilkan tabel target, realisasi skor valid, persentase pencapaian, dan status seluruh unit.
5. Periode terbaru yang memiliki data atau target dipilih secara otomatis saat aplikasi dibuka.
6. Pengguna umum dapat membuka tab Riwayat laporan unit untuk melihat laporan dan status verifikasi.
7. Jika URL sudah pernah dilaporkan, halaman input menampilkan informasi bahwa laporan sudah tercatat dan mengarahkan pengguna ke riwayat. Pesan tersebut tidak lagi ditampilkan sebagai error.
8. Laporan dengan status ditolak tetap dapat diajukan ulang sesuai mekanisme yang sudah ada pada database query.

## Cara memasang
1. Hentikan aplikasi dengan Ctrl+C.
2. Buat salinan cadangan folder proyek dan database `data.db` atau database PostgreSQL yang digunakan.
3. Ekstrak isi ZIP ini ke folder proyek. Izinkan penggantian file aplikasi.
4. Jangan menghapus atau mengganti `data.db`, file `.streamlit/secrets.toml`, maupun konfigurasi koneksi database milik Anda.
5. Pastikan folder `assets` berada sejajar dengan `app.py`.
6. Jalankan:
   `python -m streamlit run app.py`

## Catatan penting
- ZIP ini tidak menyertakan virtual environment, database, maupun file rahasia koneksi. Data historis tetap berada pada database yang sudah Anda gunakan.
- Dashboard menghitung realisasi dari konten berstatus `valid`. Konten `pending` atau ditolak tidak masuk skor final.
- Dashboard publik melalui token menampilkan ringkasan seluruh unit. Input laporan tetap terkunci pada unit yang terkait dengan token.
- Pemeriksaan yang dilakukan di sini mencakup pemeriksaan sintaks seluruh 19 file Python. Integrasi terhadap database lokal dan uji browser langsung tetap perlu dilakukan pada komputer Anda.
