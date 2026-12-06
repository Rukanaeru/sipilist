"""Impor data kerusakan nyata (CSV/Excel) dan ekspor rekap laporan."""

from __future__ import annotations

import io
import re
from datetime import datetime

import pandas as pd

from . import config as K
from . import db
from . import logika as L

# Nama kolom yang dikenali (huruf kecil, tanpa spasi berlebih) → kolom SIPILIST.
ALIAS = {
    "waktu_lapor": ["waktu_lapor", "tanggal", "tgl", "tanggal lapor", "tanggal laporan", "waktu", "tgl lapor",
                    "tanggal kerusakan", "tanggal pengaduan"],
    "nama_pelapor": ["nama_pelapor", "pelapor", "nama", "nama pelapor"],
    "nim_nip": ["nim_nip", "nim", "nip", "nim/nip"],
    "peran": ["peran", "status pelapor"],
    "gedung": ["gedung", "nama gedung", "bangunan"],
    "lantai": ["lantai", "lt"],
    "ruangan": ["ruangan", "ruang", "lokasi", "nama ruang", "lokasi kerusakan"],
    "kategori": ["kategori", "jenis kerusakan", "jenis", "item", "fasilitas", "komponen", "jenis fasilitas"],
    "deskripsi": ["deskripsi", "keterangan", "uraian", "uraian kerusakan", "detail", "permasalahan", "keluhan"],
    "status": ["status", "status perbaikan", "kondisi"],
    "waktu_selesai": ["waktu_selesai", "tanggal selesai", "tgl selesai", "selesai"],
    "teknisi": ["teknisi", "petugas", "pelaksana"],
    "biaya": ["biaya", "biaya perbaikan", "harga"],
    "jumlah_unit": ["jumlah_unit", "jumlah", "unit", "qty"],
}

KOLOM_TEMPLAT = ["waktu_lapor", "gedung", "lantai", "ruangan", "kategori", "deskripsi", "status",
                 "waktu_selesai", "teknisi", "biaya", "jumlah_unit", "nama_pelapor", "nim_nip"]


def templat_csv() -> bytes:
    contoh = pd.DataFrame([{
        "waktu_lapor": "2026-11-03 09:15", "gedung": K.GEDUNG[0], "lantai": "2", "ruangan": "201",
        "kategori": "AC", "deskripsi": "AC tidak dingin dan bocor", "status": "Selesai",
        "waktu_selesai": "2026-11-05 14:00", "teknisi": "Tim MEP (Listrik & AC)", "biaya": 150000,
        "jumlah_unit": 1, "nama_pelapor": "", "nim_nip": "",
    }], columns=KOLOM_TEMPLAT)
    return contoh.to_csv(index=False).encode("utf-8")


def baca_file(nama: str, isi: bytes) -> pd.DataFrame:
    if nama.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(isi))
    teks = isi.decode("utf-8-sig", errors="replace")
    pemisah = ";" if teks.splitlines()[0].count(";") > teks.splitlines()[0].count(",") else ","
    return pd.read_csv(io.StringIO(teks), sep=pemisah)


def petakan_kolom(df: pd.DataFrame) -> dict[str, str]:
    """Kembalikan {kolom_sipilist: kolom_di_file} untuk kolom yang dikenali."""
    bersih = {re.sub(r"\s+", " ", str(c)).strip().lower(): c for c in df.columns}
    peta = {}
    for tujuan, alias in ALIAS.items():
        for a in alias:
            if a in bersih:
                peta[tujuan] = bersih[a]
                break
    return peta


def _status(teks: str, ada_selesai: bool) -> str:
    t = (teks or "").strip().lower()
    for s in K.STATUS:
        if t == s.lower():
            return s
    if any(k in t for k in ("tolak", "batal")):
        return K.DITOLAK
    if any(k in t for k in ("selesai", "sudah", "beres", "done", "baik")):
        return K.SELESAI
    if any(k in t for k in ("proses", "dikerjakan", "perbaikan", "sedang")):
        return K.SEDANG
    if "terima" in t:
        return K.DITERIMA
    return K.SELESAI if ada_selesai else K.MENUNGGU


def _waktu(v) -> datetime | None:
    if v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() == "":
        return None
    t = pd.to_datetime(v, dayfirst=not re.match(r"^\d{4}-", str(v)), errors="coerce")
    return None if pd.isna(t) else t.to_pydatetime().replace(microsecond=0, tzinfo=None)


def _teks(v, bawaan: str = "") -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return bawaan
    return str(v).strip() or bawaan


def impor_dataframe(df: pd.DataFrame, gedung_bawaan: str | None = None) -> dict:
    """Masukkan baris-baris data nyata. Kembalikan ringkasan {masuk, dilewati: [(baris, alasan)]}."""
    peta = petakan_kolom(df)
    hasil = {"masuk": 0, "dilewati": [], "peta": peta}
    if "kategori" not in peta and "deskripsi" not in peta:
        raise L.GalatValidasi("File harus punya kolom 'kategori' atau 'deskripsi' (keterangan kerusakan).")
    if "waktu_lapor" not in peta:
        raise L.GalatValidasi("File harus punya kolom tanggal laporan (mis. 'tanggal' atau 'waktu_lapor').")

    def ambil(row, kolom, bawaan=""):
        return row[peta[kolom]] if kolom in peta else bawaan

    for i, row in df.iterrows():
        nomor = i + 2  # nomor baris di Excel (baris 1 = judul)
        waktu = _waktu(ambil(row, "waktu_lapor", None))
        if not waktu:
            hasil["dilewati"].append((nomor, "tanggal laporan kosong/tidak terbaca"))
            continue
        desk = _teks(ambil(row, "deskripsi"))
        kat_asli = _teks(ambil(row, "kategori"))
        kat = L.normalisasi_kategori(kat_asli, desk)
        if not kat:
            hasil["dilewati"].append((nomor, f"kategori '{kat_asli or desk[:30]}' tidak dikenali"))
            continue
        gedung = _teks(ambil(row, "gedung"), gedung_bawaan or "")
        if not gedung:
            hasil["dilewati"].append((nomor, "gedung kosong"))
            continue
        selesai = _waktu(ambil(row, "waktu_selesai", None))
        status = _status(_teks(ambil(row, "status")), selesai is not None)
        try:
            unit = max(1, int(float(_teks(ambil(row, "jumlah_unit"), "1"))))
        except ValueError:
            unit = 1
        if not desk:
            desk = f"{kat_asli or kat} rusak"
        if kat_asli and kat_asli.lower() not in desk.lower():
            desk = f"[{kat_asli}] {desk}"
        p = L.hitung_prioritas(kat, "Sedang", desk, unit, False)
        try:
            biaya = int(float(re.sub(r"[^\d.]", "", _teks(ambil(row, "biaya"))) or "nan"))
        except ValueError:
            biaya = None
        teknisi = _teks(ambil(row, "teknisi")) or None
        baris = {
            "waktu_lapor": db._iso(waktu),
            "nama_pelapor": _teks(ambil(row, "nama_pelapor"), "Data Pengelola Gedung"),
            "nim_nip": _teks(ambil(row, "nim_nip"), "-"), "peran": _teks(ambil(row, "peran"), "Lainnya"),
            "gedung": gedung, "lantai": _teks(ambil(row, "lantai")),
            "ruangan": _teks(ambil(row, "ruangan"), "-"), "kategori": kat, "deskripsi": desk,
            "urgensi": "Sedang", "jumlah_unit": unit, "ganggu_kbm": 0,
            "skor_prioritas": p.skor, "prioritas": p.tingkat,
            "target_selesai": L.tambah_hari_kerja(waktu.date(), p.target_hari).isoformat(),
            "status": status, "teknisi": teknisi, "biaya": biaya, "sumber": "impor", "ada_foto": 0,
        }
        rw = [(waktu, "kirim", "Laporan dicatat (impor data pengelola)", None)]
        if status == K.SELESAI:
            if selesai and selesai >= waktu:
                baris["waktu_selesai"] = db._iso(selesai)
                rw.append((selesai, "selesai", "Perbaikan selesai", None))
            baris["catatan_selesai"] = "Data impor"
        elif status == K.DITOLAK:
            baris["alasan_tolak"] = "Data impor"
        db.simpan_mentah(baris, rw)
        hasil["masuk"] += 1
    return hasil


def ekspor_df() -> pd.DataFrame:
    df = db.semua_laporan().sort_values("id")
    df["lama_perbaikan_hari"] = [L.lama_perbaikan_hari(r) for r in df.to_dict("records")]
    return df


def ke_excel(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        df.to_excel(xw, index=False, sheet_name="Laporan")
    return buf.getvalue()
