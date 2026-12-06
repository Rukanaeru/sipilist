"""Komponen tampilan bersama + halaman untuk pelapor (Beranda, Buat Laporan, Lacak, Tentang)."""

from __future__ import annotations

import io
from datetime import datetime

import pandas as pd
import streamlit as st

from . import config as K
from . import db
from . import logika as L

WARNA_STATUS = {K.MENUNGGU: "orange", K.DITERIMA: "blue", K.SEDANG: "violet", K.SELESAI: "green",
                K.DITOLAK: "red"}
WARNA_PRIORITAS = {"Darurat": "red", "Tinggi": "orange", "Sedang": "blue", "Rendah": "gray"}
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]


# ---------------------------------------------------------------------------
# Format & komponen kecil
# ---------------------------------------------------------------------------

def tgl(v, jam: bool = True) -> str:
    if L.kosong(v):
        return "-"
    d = datetime.fromisoformat(str(v))
    teks = f"{HARI[d.weekday()]}, {d.day} {BULAN[d.month - 1]} {d.year}"
    if jam and len(str(v)) > 10:
        teks += f" · {d:%H.%M} WIB"
    return teks


def rupiah(v) -> str:
    if L.kosong(v):
        return "-"
    return "Rp" + f"{int(v):,}".replace(",", ".")


def badge_status(s: str) -> str:
    return f":{WARNA_STATUS.get(s, 'gray')}-badge[{s}]"


def badge_prioritas(p: str) -> str:
    return f":{WARNA_PRIORITAS.get(p, 'gray')}-badge[Prioritas {p}]"


def kecilkan_foto(isi: bytes, sisi_maks: int = 1280) -> bytes:
    """Perkecil foto (JPEG ±200–400 KB) agar database tidak cepat penuh."""
    from PIL import Image, ImageOps
    img = Image.open(io.BytesIO(isi))
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((sisi_maks, sisi_maks))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=80, optimize=True)
    return out.getvalue()


def langkah_status(lap: dict):
    """Bilah kemajuan 4 langkah seperti di aplikasi versi React."""
    if lap["status"] == K.DITOLAK:
        st.error(f"**Laporan ditolak.** Alasan: {lap.get('alasan_tolak') or '-'}")
        return
    urutan = [K.MENUNGGU, K.DITERIMA, K.SEDANG, K.SELESAI]
    posisi = urutan.index(lap["status"])
    kolom = st.columns(4)
    for i, (k, s) in enumerate(zip(kolom, urutan)):
        tanda = ":material/check_circle:" if i < posisi or s == K.SELESAI and posisi == 3 else (
            ":material/radio_button_checked:" if i == posisi else ":material/radio_button_unchecked:")
        warna = "green" if i <= posisi else "gray"
        k.markdown(f":{warna}[{tanda} **{s}**]")
    st.progress((posisi + 1) / 4)


def detail_laporan(lap: dict, tampilkan_pelapor: bool = False):
    """Kartu detail sebuah laporan: status, info, jadwal, foto, dan riwayat."""
    terlambat = L.terlambat(lap)
    st.markdown(f"### {lap['kode']} · {lap['kategori']}")
    st.markdown(f"{badge_status(lap['status'])} {badge_prioritas(lap['prioritas'])} "
                + (":red-badge[:material/schedule: Melewati target]" if terlambat else ""))
    langkah_status(lap)

    kiri, kanan = st.columns([3, 2], gap="large")
    with kiri:
        info = {
            "Lokasi": f"{lap['gedung']}, lantai {lap['lantai'] or '-'}, ruang {lap['ruangan']}",
            "Dilaporkan": tgl(lap["waktu_lapor"]),
            "Target selesai": tgl(lap["target_selesai"], jam=False),
            "Jumlah unit rusak": f"{lap['jumlah_unit']} unit",
            "Urgensi (pelapor)": lap["urgensi"],
        }
        if tampilkan_pelapor:
            info["Pelapor"] = f"{lap['nama_pelapor']} ({lap['peran']}, {lap['nim_nip']})"
        st.markdown("\n".join(f"- **{k}:** {v}" for k, v in info.items()))
        st.markdown("**Deskripsi kerusakan**")
        st.info(lap["deskripsi"])
        if not L.kosong(lap.get("jadwal_tanggal")):
            with st.container(border=True):
                st.markdown(f"**:material/event: Jadwal perbaikan:** {tgl(lap['jadwal_tanggal'], jam=False)}")
                st.markdown(f"**Tim:** {lap.get('teknisi') or '-'}")
                st.caption(f"Catatan teknis: {lap.get('catatan_teknis') or '-'}")
        if lap["status"] == K.SELESAI:
            with st.container(border=True):
                lama = L.lama_perbaikan_hari(lap)
                durasi = "" if lama is None else (f" (lama {lama} hari)" if lama >= 1 else
                                                  f" (lama {max(1, round(lama * 24))} jam)")
                st.markdown(f"**:material/task_alt: Selesai:** {tgl(lap['waktu_selesai'])}{durasi}")
                st.caption(f"Hasil: {lap.get('catatan_selesai') or '-'} · Biaya: {rupiah(lap.get('biaya'))}")
    with kanan:
        foto = db.ambil_foto(int(lap["id"])) if lap.get("ada_foto") else None
        if foto:
            st.image(foto, caption="Foto kerusakan", use_container_width=True)
        else:
            st.caption("Tidak ada foto.")
        st.markdown("**Riwayat**")
        for r in reversed(db.riwayat(int(lap["id"]))):
            st.markdown(f"**{r['judul']}**  \n:gray[{tgl(r['waktu'])}]"
                        + (f"  \n{r['ket']}" if r.get("ket") else ""))


def tabel_ringkas(df: pd.DataFrame, **kw):
    kolom = {
        "kode": st.column_config.TextColumn("Kode"),
        "waktu_lapor": st.column_config.DatetimeColumn("Waktu lapor", format="D MMM YYYY, HH:mm"),
        "gedung": "Gedung", "ruangan": "Ruang", "kategori": "Kategori",
        "prioritas": "Prioritas", "status": "Status",
    }
    df = df.copy()
    if "waktu_lapor" in df:
        df["waktu_lapor"] = pd.to_datetime(df["waktu_lapor"])
    return st.dataframe(df[[c for c in kolom if c in df]], column_config=kolom, hide_index=True,
                        use_container_width=True, **kw)


# ---------------------------------------------------------------------------
# Halaman: Beranda
# ---------------------------------------------------------------------------

def halaman_beranda():
    st.title(K.NAMA_APLIKASI)
    st.markdown(f"**{K.KEPANJANGAN}** — laporkan fasilitas gedung yang rusak, seperti AC yang tidak dingin atau "
                "lampu yang mati, lalu pantau perbaikannya sampai selesai.")

    a, b, c = st.columns(3)
    with a.container(border=True):
        st.markdown("#### :material/edit_note: 1 · Input")
        st.write("Pelapor mengisi lokasi, kategori, deskripsi, tingkat urgensi, dan foto kerusakan.")
    with b.container(border=True):
        st.markdown("#### :material/settings: 2 · Proses")
        st.write("Sistem memeriksa isian, memberi kode, menghitung **skor prioritas** dan target selesai, "
                 "lalu admin menjadwalkan perbaikan.")
    with c.container(border=True):
        st.markdown("#### :material/assignment_turned_in: 3 · Output")
        st.write("Bukti laporan, status & jadwal yang bisa dilacak, serta dasbor dan rekap untuk pengelola.")

    df = db.semua_laporan()
    aktif = df[df["status"].isin(K.STATUS_AKTIF)]
    selesai = df[df["status"] == K.SELESAI]
    lama = [L.lama_perbaikan_hari(r) for r in selesai.to_dict("records")]
    lama = [x for x in lama if x is not None]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total laporan", len(df))
    m2.metric("Sedang ditangani", len(aktif))
    m3.metric("Sudah diperbaiki", len(selesai))
    m4.metric("Rata-rata lama perbaikan", f"{sum(lama) / len(lama):.1f} hari" if lama else "-")

    k1, k2 = st.columns(2)
    if k1.button("Buat laporan kerusakan", type="primary", icon=":material/add_a_photo:",
                 use_container_width=True):
        st.switch_page(st.session_state["_halaman"]["lapor"])
    if k2.button("Lacak laporan saya", icon=":material/search:", use_container_width=True):
        st.switch_page(st.session_state["_halaman"]["lacak"])

    st.subheader("Laporan terbaru")
    st.caption("Nama pelapor tidak ditampilkan di daftar umum.")
    tabel_ringkas(df.head(10))
    if db.jumlah_per_sumber().get("contoh"):
        st.caption(":material/info: Sebagian laporan di atas adalah **data contoh** untuk demonstrasi. "
                   "Admin bisa menghapusnya di menu Admin → Data.")


# ---------------------------------------------------------------------------
# Halaman: Buat Laporan (INPUT → PROSES → OUTPUT)
# ---------------------------------------------------------------------------

def _bukti_laporan(lap: dict):
    st.success(f"Laporan **{lap['kode']}** berhasil dikirim. Simpan kode ini untuk melacak laporanmu.",
               icon=":material/check_circle:")
    with st.container(border=True):
        a, b, c = st.columns(3)
        a.metric("Kode laporan", lap["kode"])
        b.metric("Prioritas", f"{lap['prioritas']} (skor {lap['skor_prioritas']})")
        c.metric("Target selesai", tgl(lap["target_selesai"], jam=False).split(", ")[1])
        st.markdown(f"{badge_status(lap['status'])} {badge_prioritas(lap['prioritas'])}")
        st.markdown("**Bagaimana prioritas dihitung**")
        rincian = pd.DataFrame(lap["rincian_prioritas"], columns=["Faktor", "Poin"])
        st.dataframe(rincian, hide_index=True, use_container_width=True)
        st.caption("Skor ≥ 8 = Darurat (1 hari kerja) · 5–7 = Tinggi (3 hari) · 3–4 = Sedang (7 hari) · "
                   "0–2 = Rendah (14 hari).")
    for dup in lap.get("duplikat", []):
        st.warning(f"Ada laporan serupa yang masih aktif: **{dup['kode']}** ({dup['status']}, "
                   f"{tgl(dup['waktu_lapor'])}). Admin akan memeriksa apakah ini duplikat.",
                   icon=":material/content_copy:")


def halaman_lapor():
    st.title("Buat laporan kerusakan")

    hasil = st.session_state.get("laporan_terkirim")
    if hasil:
        _bukti_laporan(hasil)
        a, b = st.columns(2)
        if a.button("Buat laporan lain", icon=":material/add:", use_container_width=True):
            st.session_state.pop("laporan_terkirim")
            st.rerun()
        if b.button("Lacak laporan ini", type="primary", icon=":material/search:", use_container_width=True):
            st.session_state["lacak_kode"] = hasil["kode"]
            st.session_state["lacak_nim"] = hasil["nim_nip"]
            st.session_state.pop("laporan_terkirim")
            st.switch_page(st.session_state["_halaman"]["lacak"])
        return

    st.caption("Kolom bertanda * wajib diisi.")
    ingat = st.session_state.get("pelapor", {})
    with st.form("form_lapor"):
        st.markdown("##### 1. Data pelapor")
        a, b, c = st.columns([3, 2, 2])
        nama = a.text_input("Nama lengkap *", value=ingat.get("nama", ""), max_chars=80)
        nim = b.text_input("NIM / NIP *", value=ingat.get("nim", ""), max_chars=18,
                           help="Dipakai bersama kode laporan untuk melacak status.")
        peran = c.selectbox("Peran *", K.PERAN, index=K.PERAN.index(ingat.get("peran", "Mahasiswa")))

        st.markdown("##### 2. Lokasi")
        a, b, c = st.columns([3, 1, 2])
        gedung = a.selectbox("Gedung *", K.GEDUNG)
        lantai = b.text_input("Lantai", max_chars=5)
        ruangan = c.text_input("Ruangan *", placeholder="mis. 201, Toilet Lt. 2", max_chars=100)

        st.markdown("##### 3. Kerusakan")
        kategori = st.selectbox("Kategori *", list(K.KATEGORI),
                                format_func=lambda k: f"{k} — {K.KATEGORI[k]['ket']}")
        deskripsi = st.text_area("Deskripsi kerusakan *", height=110, max_chars=2000,
                                 placeholder="Contoh: AC di ruang 201 tidak dingin dan bocor, air menetes ke lantai "
                                             "dekat stop kontak sejak pagi.")
        a, b, c = st.columns([3, 2, 3])
        urgensi = a.radio("Tingkat urgensi menurut kamu *", list(K.URGENSI), index=1, horizontal=True)
        unit = b.number_input("Jumlah unit rusak", min_value=1, max_value=500, value=1, step=1)
        c.write("")
        kbm = c.checkbox("Mengganggu kegiatan belajar-mengajar")
        foto = st.file_uploader("Foto kerusakan (disarankan)", type=["jpg", "jpeg", "png", "webp"])

        setuju = st.checkbox("Saya menyatakan laporan ini benar dan dapat dipertanggungjawabkan. *")
        kirim = st.form_submit_button("Kirim laporan", type="primary", icon=":material/send:",
                                      use_container_width=True)

    if not kirim:
        return
    data = {"nama_pelapor": nama, "nim_nip": nim, "peran": peran, "gedung": gedung, "lantai": lantai,
            "ruangan": ruangan, "kategori": kategori, "deskripsi": deskripsi, "urgensi": urgensi,
            "jumlah_unit": int(unit), "ganggu_kbm": kbm}
    galat = L.validasi_laporan(data)
    if not setuju:
        galat.append("Centang pernyataan kebenaran laporan.")
    if galat:
        st.error("Laporan belum bisa dikirim:\n" + "\n".join(f"- {g}" for g in galat), icon=":material/error:")
        return
    gambar = None
    if foto is not None:
        try:
            gambar = kecilkan_foto(foto.getvalue())
        except Exception:
            st.error("Foto tidak bisa dibaca. Coba file JPG atau PNG lain.")
            return
    duplikat = db.cari_duplikat(gedung, ruangan, kategori)
    try:
        lap = db.buat_laporan(data, gambar)
    except L.GalatValidasi as e:
        st.error(str(e))
        return
    lap["duplikat"] = duplikat
    st.session_state["pelapor"] = {"nama": nama.strip(), "nim": nim.strip(), "peran": peran}
    st.session_state["laporan_terkirim"] = lap
    st.rerun()


# ---------------------------------------------------------------------------
# Halaman: Lacak laporan
# ---------------------------------------------------------------------------

def halaman_lacak():
    st.title("Lacak laporan")
    ingat = st.session_state.get("pelapor", {})
    with st.form("form_lacak"):
        a, b = st.columns(2)
        kode = a.text_input("Kode laporan", value=st.session_state.get("lacak_kode", ""), placeholder="SPL-0001")
        nim = b.text_input("NIM / NIP pelapor", value=st.session_state.get("lacak_nim", ingat.get("nim", "")))
        cari = st.form_submit_button("Lacak", type="primary", icon=":material/search:")
    if cari:
        st.session_state["lacak_kode"], st.session_state["lacak_nim"] = kode.strip(), nim.strip()
    kode, nim = st.session_state.get("lacak_kode", ""), st.session_state.get("lacak_nim", "")
    if not nim:
        st.caption("Masukkan kode dan NIM/NIP yang dipakai saat melapor. Kosongkan kode untuk melihat semua "
                   "laporanmu.")
        return

    if kode:
        lap = db.lacak(kode, nim)
        if not lap:
            st.warning("Laporan tidak ditemukan. Periksa kembali kode dan NIM/NIP.")
            return
        with st.container(border=True):
            detail_laporan(lap)
        return

    df = db.laporan_milik(nim)
    if df.empty:
        st.info("Belum ada laporan dengan NIM/NIP ini.")
        return
    st.markdown(f"**{len(df)} laporan** atas NIM/NIP {nim}. Pilih satu baris untuk melihat detailnya.")
    pilih = tabel_ringkas(df, on_select="rerun", selection_mode="single-row", key=f"tabel_lacak_{nim}_{len(df)}")
    baris = pilih.selection.rows if pilih else []
    if baris and baris[0] < len(df):
        lap = db.lacak(df.iloc[baris[0]]["kode"], nim)
        with st.container(border=True):
            detail_laporan(lap)


# ---------------------------------------------------------------------------
# Halaman: Tentang
# ---------------------------------------------------------------------------

def halaman_tentang():
    st.title("Tentang SIPILIST")
    st.markdown(f"""
**{K.NAMA_APLIKASI}** ({K.KEPANJANGAN}) adalah aplikasi perawatan dan pemeliharaan gedung. Pengguna gedung
melaporkan fasilitas interior yang rusak, seperti alat pendingin (AC) dan lampu penerangan, secara online.
Pengelola gedung lalu memverifikasi, menjadwalkan, dan menyelesaikan perbaikannya.

Aplikasi ini dibuat dengan **Python** dan **Streamlit**, dengan database **SQLite**.

Tugas Akhir mata kuliah **{K.MATA_KULIAH}** · {K.INSTANSI}
""")
    st.subheader(K.KELOMPOK)
    st.dataframe(pd.DataFrame(K.ANGGOTA, columns=["Nama lengkap", "NIM"]), hide_index=True,
                 use_container_width=True)

    st.subheader("Alur input → proses → output")
    st.markdown(f"""
| Tahap | Yang terjadi |
|---|---|
| **Input** | Pelapor mengisi data diri, lokasi, kategori, deskripsi, urgensi, jumlah unit, dan foto. |
| **Proses** | Validasi isian → batas {K.BATAS_LAPORAN_HARIAN} laporan/hari per NIM → cek laporan serupa → kode `SPL-xxxx` → skor prioritas → target selesai (hari kerja). Admin lalu menerima/menolak (wajib alasan), menjadwalkan, memulai, dan menyelesaikan perbaikan. |
| **Output** | Bukti laporan dan rincian prioritas, status dan riwayat yang bisa dilacak, dasbor statistik, serta rekap CSV/Excel. |
""")
    st.subheader("Cara menghitung prioritas")
    bobot = pd.DataFrame([(k, v["bobot"]) for k, v in K.KATEGORI.items()], columns=["Kategori", "Bobot"])
    a, b = st.columns(2)
    a.dataframe(bobot, hide_index=True, use_container_width=True)
    b.markdown("""
- Urgensi pelapor: Rendah 0 · Sedang 1 · Tinggi 2
- Ada kata tanda bahaya (korslet, percikan, asap, jebol, …): **+3**
- Ada kata tanda kerusakan (bocor, mati, tidak dingin, …): **+1**
- 3 unit atau lebih rusak: **+1**
- Mengganggu kegiatan belajar-mengajar: **+1**
""")
    st.markdown("**Skor ≥ 8 → Darurat** (1 hari kerja) · **5–7 → Tinggi** (3 hari) · **3–4 → Sedang** (7 hari) · "
                "**0–2 → Rendah** (14 hari)")
