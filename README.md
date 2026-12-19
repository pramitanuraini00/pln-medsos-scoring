# PLN Medsos Scoring v3

Aplikasi Streamlit untuk pelaporan, verifikasi, penilaian konten media sosial, target unit, dan laporan PLN UID S2JB.

## Menjalankan lokal

1. Gunakan Python 3.10 atau lebih baru.
2. Buka terminal pada folder proyek.
3. Buat virtual environment dan aktifkan.
4. Pasang dependensi:

   ```bash
   python -m venv .venv
   # Windows PowerShell
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

5. Buat akun admin pertama:

   ```bash
   python init_db.py
   ```

6. Jalankan aplikasi:

   ```bash
   streamlit run app.py
   ```

Database SQLite lokal dibuat sebagai `data.db`. Jika sudah memiliki database v2, letakkan file database lama pada folder proyek dengan nama `data.db` sebelum menjalankan v3. Migrasi v3 bersifat aditif dan menambahkan kolom/tabel baru tanpa menghapus tabel atau baris historis.

## Deploy

Untuk penggunaan bersama dan penyimpanan yang stabil, gunakan PostgreSQL/Supabase melalui `DATABASE_URL` pada Streamlit Secrets. Jangan menyimpan password atau token di GitHub. SQLite lokal cocok untuk uji coba satu lingkungan, bukan penggunaan multi-instance.

## Akses pelapor umum

1. Login sebagai `admin_induk`.
2. Buka `Master & Impor` lalu tab `Akun pengguna`.
3. Pilih unit, isi label link, masa berlaku, lalu buat link pelaporan.
4. Salin parameter `?token=...` dan tempelkan pada URL aplikasi yang sudah dipublikasikan.
5. Bagikan link kepada pegawai, anak magang, atau tenaga kontrak unit tersebut.
6. Nonaktifkan token dari tabel token jika link tidak boleh digunakan lagi.

Token mentah hanya ditampilkan saat dibuat. Database menyimpan hash token. Siapa pun yang memiliki link dapat mengirim laporan ke unit terkait, tetapi tidak dapat melihat dashboard, data unit lain, atau melakukan verifikasi.

## Target

Pada tab `Bobot skor (TEMP)`, admin dapat menetapkan target bulanan atau target periode khusus. Pilih periode yang sama pada sidebar agar pencapaian tampil di dashboard.

## Penilaian TEMP

`data/temp_rules.json` memuat ambang penilaian yang diekstrak dari sheet TEMP workbook yang diberikan. Admin dapat memperbarui aturan melalui impor workbook pada tab `Impor kertas kerja` atau mengedit tabel aturan bertingkat pada tab `Bobot skor (TEMP)`. Skor otomatis hanya dihitung jika metrik tersedia dan ambang aturan terpenuhi. Skor historis dari spreadsheet disimpan di `sheet_score` dan tidak ditimpa oleh perhitungan ulang.

## Pembacaan metrik otomatis

Sistem mencoba oEmbed YouTube/TikTok dan metadata publik halaman. Jumlah likes, komentar, dan views hanya disimpan bila halaman benar-benar menyediakan angka yang dapat dibaca. Platform dapat membatasi akses, meminta login, mengubah struktur halaman, atau tidak mempublikasikan metrik. Dalam kondisi itu status menjadi `metrik_kosong` atau `privat_atau_login`; aplikasi tidak mengarang angka nol. Tidak ada API key atau kredensial akun pribadi yang digunakan.

## Pembaruan metrik berkala

Jalankan dari folder proyek:

```bash
python -m jobs.refresh_metrics
```

Untuk jadwal rutin, jalankan melalui Task Scheduler (Windows) atau cron (Linux). Pengambilan otomatis tunduk pada batas akses dan kebijakan masing-masing platform.

## Backup

Sebelum deploy atau migrasi, backup database `data.db` atau lakukan backup PostgreSQL. Jangan menghapus database v2 sebelum memastikan dashboard v3 membaca data historis dengan benar.
