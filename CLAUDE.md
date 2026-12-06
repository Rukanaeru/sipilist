# CLAUDE.md — Catatan serah-terima SIPILIST versi Python (Streamlit)

Dibaca otomatis oleh Claude Code. Status per 6 Desember 2026.

## Pemilik & konteks
- Ruben Chrisavril Fortessimo Purba (Teknik Sipil, TRKBG A, FT UNJ). Bukan programmer profesional: jelaskan dengan
  langkah konkret dalam **Bahasa Indonesia**. Teks UI berbahasa Indonesia.
- Tugas Akhir **Data Raya**, **Kelompok 2** (anggota dan NIM di `sipilist/config.py` → `ANGGOTA`).
- Arahan dosen:
  1. Program sederhana **Python**, interaktif, input-proses-output.
  2. Program **MapReduce** untuk analisis kuantitatif.
  3. Output: Laporan (Tujuan, Flowchart, Pembahasan, Kesimpulan), source code, PPT.
  - Presentasi 20 menit. Kumpul paling lambat **Senin 14 Des 2026 pukul 12.00 WIB**.
  - 7 Des: update progres (asynchronous).
- Versi React + Supabase sebelumnya (`SIPILIST-app`, lihat CLAUDE.md di sana) tetap ada, tetapi **tidak memenuhi syarat
  Python**. Keputusan pemilik: buat versi Python dengan Streamlit.
- Pengelola gedung FT punya **data kerusakan nyata**: rencananya dipakai untuk MapReduce dan diimpor ke aplikasi.

## Keputusan
- Streamlit + SQLite. Ditayangkan di **Streamlit Community Cloud** (panduan di README bagian A). Pemilik yang
  melakukan deploy (butuh akun GitHub + login share.streamlit.io).
- stlite/Pyodide sebagai artifact claude.ai **tidak bisa**: CSP artifact `connect-src 'self'`, sehingga Pyodide dan
  paket-paketnya tidak bisa diunduh dari CDN. Jangan dicoba lagi.
- Admin = satu kata sandi dari `st.secrets["ADMIN_PASSWORD"]` / env `SIPILIST_ADMIN_PASSWORD`. Tanpa itu, mode demo
  dengan sandi `sipilist2026` yang ditampilkan di layar (sengaja, agar dosen bisa mencoba).
- Pelapor tanpa login. Pelacakan memakai kode + NIM/NIP yang cocok.
- Status dan kategori sama persis dengan versi React.

## Aturan saat mengubah kode
- Logika murni di `sipilist/logika.py`, akses data di `sipilist/db.py`, tampilan di `ui.py` / `admin.py`.
- Setiap aturan baru diberi uji di `tests/test_logika.py`, lalu jalankan `python -m pytest tests`.
- Widget yang berulang wajib diberi `key` unik (pernah terjadi galat StreamlitDuplicateElementId).
- Tabel dengan pilihan baris: kunci tabel ikut isi daftar (lihat `_kelola`) agar nomor baris lama tidak menunjuk ke
  laporan lain.
- Nilai kosong dari pandas berupa NaN: pakai `L.kosong()`.

## Status
Selesai dan teruji:
- 10 uji pytest lolos.
- Uji Playwright pada Streamlit 1.68 lokal, tanpa exception:
  - lapor (galat validasi, unggah foto, prioritas Darurat) → bukti → lacak;
  - admin: sandi salah ditolak, Terima → Jadwal → Mulai → Selesai;
  - impor Excel (3 masuk, 1 CCTV dilewati);
  - tampilan HP 390 px.

Belum:
- Deploy ke Streamlit Cloud (oleh pemilik).
- Program MapReduce.
- Laporan + flowchart.
- PPT.

## Berikutnya
1. Pendampingan deploy, lalu uji alamat online.
2. Program MapReduce (Python murni, Map → Shuffle → Reduce, `multiprocessing`) atas data nyata FT + rekap ekspor
   aplikasi. Tunggu file data dari pemilik.
3. Laporan (Tujuan, Flowchart, Pembahasan, Kesimpulan) dan PPT 20 menit.
4. Opsional: penyimpanan permanen ke Postgres/Supabase, karena SQLite di Streamlit Cloud bisa ter-reset.
