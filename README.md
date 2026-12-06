# SIPILIST (versi Python / Streamlit)

**Sistem Informasi Pemeliharaan & Pelaporan Kerusakan Gedung**
Tugas Akhir Data Raya — Kelompok 2, Fakultas Teknik Universitas Negeri Jakarta.

Aplikasi online untuk melaporkan fasilitas interior gedung yang rusak (AC, lampu, plumbing, pintu, dll.)
dengan alur **input → proses → output**:

| Tahap | Isi |
|---|---|
| **Input** | Pelapor mengisi nama, NIM/NIP, lokasi (gedung, lantai, ruang), kategori, deskripsi, urgensi, jumlah unit, foto. |
| **Proses** | Validasi isian, batas 10 laporan/hari per NIM, cek laporan serupa, kode `SPL-0001`, **skor prioritas** (Darurat/Tinggi/Sedang/Rendah) dan **target selesai** dalam hari kerja. Admin: Terima/Tolak (wajib alasan) → Jadwal (wajib) → Mulai → Selesai (catatan + biaya). |
| **Output** | Bukti laporan beserta rincian skor, pelacakan status + riwayat, dasbor statistik, rekap CSV/Excel (bahan analisis MapReduce). |

Halaman: **Beranda**, **Buat laporan**, **Lacak laporan**, **Admin** (Ringkasan, Kelola laporan, Impor & ekspor, Data),
**Tentang**.

---

## A. Menayangkan secara online (Streamlit Community Cloud, gratis)

Waktu: ±15 menit. Tidak perlu memasang apa pun di komputer.

### 1. Simpan kode di GitHub
1. Buat akun di **github.com** (jika belum punya).
2. Klik **+** (kanan atas) → **New repository**.
   - Repository name: `sipilist`
   - Pilih **Public** (paling mudah) atau **Private** (bisa juga, nanti Streamlit meminta izin akses).
   - Klik **Create repository**.
3. Di halaman repo yang kosong, klik tautan **uploading an existing file**.
4. Ekstrak `SIPILIST-Streamlit.zip`, lalu **seret seluruh isinya** ke halaman GitHub: `app.py`, `requirements.txt`,
   `README.md`, folder `sipilist`, `tests`, `data`, dan `.streamlit`.
   > Folder `.streamlit` tersembunyi di Mac/Windows. Jika tidak ikut terunggah, aplikasi tetap jalan, hanya warnanya
   > bawaan. Untuk menambahkannya: di GitHub klik **Add file → Create new file**, ketik nama `.streamlit/config.toml`,
   > lalu tempel isi file `config.toml` dari zip.
5. Klik **Commit changes**.

### 2. Tayangkan di Streamlit
1. Buka **share.streamlit.io** → **Continue with GitHub** → izinkan akses.
2. Klik **Create app** → **Deploy a public app from GitHub**.
3. Isi:
   - Repository: `<nama-akun-github>/sipilist`
   - Branch: `main`
   - Main file path: `app.py`
   - App URL: misalnya `sipilist-kelompok2` (alamatnya menjadi `https://sipilist-kelompok2.streamlit.app`)
4. Buka **Advanced settings**:
   - Python version: **3.12**
   - Secrets: ketik kata sandi admin pilihan kalian:
     ```toml
     ADMIN_PASSWORD = "ganti-dengan-sandi-rahasia"
     ```
5. Klik **Deploy** dan tunggu 2–5 menit. Selesai: bagikan alamatnya ke dosen dan teman.

> Tanpa Secrets, aplikasi berjalan dalam **mode demo** dan kata sandi admin `sipilist2026` ditampilkan di halaman
> masuk. Mode ini cocok untuk dicoba dosen, tetapi jangan dipakai sungguhan.

Setiap kali file di GitHub diubah, Streamlit otomatis memperbarui aplikasinya.

### Batasan versi gratis (penting dibaca)
- **Data bisa kembali ke awal.** Database SQLite disimpan di server Streamlit yang sifatnya sementara.
  Jika aplikasi lama tidak dikunjungi lalu "tidur", di-*reboot*, atau di-*deploy* ulang, laporan yang masuk bisa hilang
  dan aplikasi kembali berisi data contoh. Untuk tugas dan demo hal ini aman.
  - Sebelum presentasi, buka aplikasinya lebih dulu agar "bangun" (±1 menit).
  - Unduh rekap secara berkala di **Admin → Impor & ekspor → Unduh Excel**.
  - Data pengelola gedung bisa diimpor ulang kapan saja.
  - Untuk penyimpanan permanen, database bisa dipindah ke Postgres (misalnya Supabase) sebagai pengembangan lanjutan.
- Foto dikecilkan otomatis (±200–400 KB) sebelum disimpan.

---

## B. Menjalankan di komputer sendiri (opsional)

Butuh Python 3.10+.

```bash
pip install -r requirements.txt
streamlit run app.py
```

Buka `http://localhost:8501`. Database tersimpan di `data/sipilist.db`.
Saat pertama kali dijalankan, database diisi **60 laporan contoh** agar dasbor tidak kosong.
Hapus lewat **Admin → Data → Hapus data contoh** sebelum memakai data nyata.

Menjalankan uji otomatis:

```bash
pip install pytest
python -m pytest tests
```

---

## C. Memasukkan data kerusakan nyata dari pengelola gedung FT

**Admin → Impor & ekspor → Impor data kerusakan**. Unggah file **Excel (.xlsx) atau CSV**.

- Wajib ada kolom **tanggal** dan **jenis kerusakan** (atau **keterangan**).
- Nama kolom umum dikenali otomatis: *Tanggal, Gedung, Lantai, Ruang/Lokasi, Jenis Kerusakan/Item, Keterangan/Uraian,
  Status, Tanggal Selesai, Teknisi/Petugas, Biaya, Jumlah*.
- Jenis kerusakan ditulis bebas lalu dipetakan otomatis, misalnya *AC Split → Tata Udara (AC)*,
  *Lampu TL → Kelistrikan & Pencahayaan*, *Kloset → Plumbing & Sanitasi*.
  Baris yang tidak dikenali (misalnya CCTV) dilewati dan dilaporkan nomor barisnya.
- Status *Selesai/Sudah/Beres* → Sudah Diperbaiki, *Proses/Dikerjakan* → Sedang Perbaikan, *Ditolak* → Laporan Ditolak.
  Jika status kosong tetapi ada tanggal selesai, laporan dianggap selesai.
- Jika file tidak punya kolom gedung, pilih satu gedung untuk semua baris.
- Ada tombol **Unduh templat CSV** sebagai contoh format.

---

## D. Cara menghitung prioritas

| Faktor | Poin |
|---|---|
| Bobot kategori: Kelistrikan & Struktur | 3 |
| Bobot kategori: AC & Plumbing | 2 |
| Bobot kategori: Arsitektur & Pintu/Furnitur | 1 |
| Urgensi menurut pelapor: Rendah / Sedang / Tinggi | 0 / 1 / 2 |
| Deskripsi memuat kata bahaya (korslet, percikan, asap, gosong, jebol, banjir, …) | +3 |
| Deskripsi memuat kata kerusakan (bocor, mati, tidak dingin, berkedip, mampet, …) | +1 |
| 3 unit atau lebih rusak | +1 |
| Mengganggu kegiatan belajar-mengajar | +1 |

| Skor | Prioritas | Target selesai |
|---|---|---|
| ≥ 8 | Darurat | 1 hari kerja |
| 5–7 | Tinggi | 3 hari kerja |
| 3–4 | Sedang | 7 hari kerja |
| 0–2 | Rendah | 14 hari kerja |

Bobot, kata kunci, dan target bisa diubah di `sipilist/config.py`.

---

## E. Struktur file

```
app.py                  Titik masuk: navigasi halaman
sipilist/config.py      Pengaturan: gedung, kategori + bobot, kata kunci, target, anggota kelompok
sipilist/logika.py      PROSES: validasi, skor prioritas, hari kerja, aturan alur status, pemetaan kategori
sipilist/db.py          Penyimpanan SQLite: laporan, foto, riwayat
sipilist/ui.py          Halaman Beranda, Buat laporan, Lacak, Tentang + komponen tampilan
sipilist/admin.py       Halaman Admin: dasbor, kelola laporan, impor/ekspor, data
sipilist/impor.py       Impor CSV/Excel data nyata, ekspor rekap
sipilist/contoh.py      Pembuat 60 data contoh (ditandai sumber='contoh')
tests/test_logika.py    Uji otomatis (pytest)
.streamlit/config.toml  Tema warna
```

Hubungan dengan versi React + Supabase (`SIPILIST-app`): nama status, kategori, dan aturan alurnya sama.
Versi Python ini dipakai untuk tugas Data Raya (syarat: dibuat dengan Python). Versi React bisa ditampilkan sebagai
pengembangan lanjutan.
