"""Penyimpanan data SIPILIST memakai SQLite (satu file, bawaan Python)."""

from __future__ import annotations

import os
import sqlite3
from datetime import date, datetime, timedelta, timezone

import pandas as pd

from . import config as K
from . import logika as L

WIB = timezone(timedelta(hours=7))
DB_PATH = os.environ.get("SIPILIST_DB", os.path.join(os.path.dirname(__file__), "..", "data", "sipilist.db"))

KOLOM_LAPORAN = [
    "id", "kode", "waktu_lapor", "nama_pelapor", "nim_nip", "peran", "gedung", "lantai", "ruangan",
    "kategori", "deskripsi", "urgensi", "jumlah_unit", "ganggu_kbm", "skor_prioritas", "prioritas",
    "target_selesai", "status", "alasan_tolak", "jadwal_tanggal", "teknisi", "catatan_teknis",
    "waktu_diterima", "waktu_mulai", "waktu_selesai", "catatan_selesai", "biaya", "ada_foto", "sumber",
]

SKEMA = """
create table if not exists laporan (
    id              integer primary key autoincrement,
    kode            text unique,
    waktu_lapor     text not null,
    nama_pelapor    text not null,
    nim_nip         text not null,
    peran           text not null,
    gedung          text not null,
    lantai          text not null default '',
    ruangan         text not null,
    kategori        text not null,
    deskripsi       text not null,
    urgensi         text not null default 'Sedang',
    jumlah_unit     integer not null default 1,
    ganggu_kbm      integer not null default 0,
    skor_prioritas  integer not null default 0,
    prioritas       text not null default 'Rendah',
    target_selesai  text,
    status          text not null default 'Menunggu Tinjauan',
    alasan_tolak    text,
    jadwal_tanggal  text,
    teknisi         text,
    catatan_teknis  text,
    waktu_diterima  text,
    waktu_mulai     text,
    waktu_selesai   text,
    catatan_selesai text,
    biaya           integer,
    ada_foto        integer not null default 0,
    sumber          text not null default 'aplikasi'
);
create table if not exists foto (
    laporan_id integer primary key references laporan(id) on delete cascade,
    data       blob not null
);
create table if not exists riwayat (
    id          integer primary key autoincrement,
    laporan_id  integer not null references laporan(id) on delete cascade,
    waktu       text not null,
    tipe        text not null,
    judul       text not null,
    ket         text
);
create index if not exists riwayat_laporan_idx on riwayat(laporan_id, waktu);
create index if not exists laporan_status_idx on laporan(status);
"""


def sekarang() -> datetime:
    return datetime.now(WIB).replace(tzinfo=None, microsecond=0)


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def koneksi() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("pragma foreign_keys = on")
    return con


def siapkan(isi_contoh: bool = True) -> None:
    """Buat tabel bila belum ada. Database kosong diisi data contoh agar demo tidak kosong."""
    with koneksi() as con:
        con.executescript(SKEMA)
        kosong = con.execute("select count(*) from laporan").fetchone()[0] == 0
    if kosong and isi_contoh:
        from .contoh import buat_data_contoh
        buat_data_contoh()


def _catat(con, laporan_id: int, waktu: datetime, tipe: str, judul: str, ket: str | None = None):
    con.execute("insert into riwayat (laporan_id, waktu, tipe, judul, ket) values (?,?,?,?,?)",
                (laporan_id, _iso(waktu), tipe, judul, ket))


# ---------------------------------------------------------------------------
# Pelapor
# ---------------------------------------------------------------------------

def jumlah_laporan_hari_ini(nim_nip: str, waktu: datetime | None = None) -> int:
    hari = (waktu or sekarang()).strftime("%Y-%m-%d")
    with koneksi() as con:
        return con.execute("select count(*) from laporan where nim_nip=? and substr(waktu_lapor,1,10)=?",
                           (nim_nip.strip(), hari)).fetchone()[0]


def cari_duplikat(gedung: str, ruangan: str, kategori: str) -> list[dict]:
    """Laporan aktif di ruangan & kategori yang sama dalam 14 hari terakhir."""
    batas = _iso(sekarang() - timedelta(days=14))
    with koneksi() as con:
        baris = con.execute(
            f"""select kode, status, waktu_lapor from laporan
                where gedung=? and lower(trim(ruangan))=lower(trim(?)) and kategori=?
                  and status in ({",".join("?" * len(K.STATUS_AKTIF))}) and waktu_lapor>=?
                order by waktu_lapor desc""",
            (gedung, ruangan, kategori, *K.STATUS_AKTIF, batas)).fetchall()
    return [dict(b) for b in baris]


def buat_laporan(d: dict, foto: bytes | None = None, waktu: datetime | None = None,
                 sumber: str = "aplikasi") -> dict:
    """Simpan laporan baru (INPUT → PROSES) dan kembalikan hasilnya (OUTPUT)."""
    galat = L.validasi_laporan(d)
    if galat:
        raise L.GalatValidasi(" ".join(galat))
    waktu = waktu or sekarang()
    if sumber == "aplikasi" and jumlah_laporan_hari_ini(d["nim_nip"], waktu) >= K.BATAS_LAPORAN_HARIAN:
        raise L.GalatValidasi(f"Batas {K.BATAS_LAPORAN_HARIAN} laporan per hari untuk NIM/NIP ini sudah tercapai.")

    p = L.hitung_prioritas(d["kategori"], d["urgensi"], d["deskripsi"], d.get("jumlah_unit", 1),
                           bool(d.get("ganggu_kbm")))
    target = L.tambah_hari_kerja(waktu.date(), p.target_hari)
    with koneksi() as con:
        cur = con.execute(
            """insert into laporan (waktu_lapor, nama_pelapor, nim_nip, peran, gedung, lantai, ruangan, kategori,
                   deskripsi, urgensi, jumlah_unit, ganggu_kbm, skor_prioritas, prioritas, target_selesai,
                   ada_foto, sumber)
               values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (_iso(waktu), d["nama_pelapor"].strip(), d["nim_nip"].strip(), d["peran"], d["gedung"].strip(),
             (d.get("lantai") or "").strip(), d["ruangan"].strip(), d["kategori"], d["deskripsi"].strip(),
             d["urgensi"], int(d.get("jumlah_unit", 1)), int(bool(d.get("ganggu_kbm"))), p.skor, p.tingkat,
             target.isoformat(), int(foto is not None), sumber))
        lid = cur.lastrowid
        con.execute("update laporan set kode=? where id=?", (L.kode_laporan(lid), lid))
        if foto is not None:
            con.execute("insert into foto (laporan_id, data) values (?,?)", (lid, foto))
        _catat(con, lid, waktu, "kirim", "Laporan dikirim",
               f"Prioritas {p.tingkat} (skor {p.skor}). Target selesai {target.isoformat()}.")
    lap = ambil_laporan(lid)
    lap["rincian_prioritas"] = p.rincian
    return lap


def ambil_laporan(laporan_id: int) -> dict | None:
    with koneksi() as con:
        b = con.execute("select * from laporan where id=?", (laporan_id,)).fetchone()
    return dict(b) if b else None


def lacak(kode: str, nim_nip: str) -> dict | None:
    """Pelapor hanya bisa melihat laporan dengan kode + NIM/NIP yang cocok."""
    with koneksi() as con:
        b = con.execute("select * from laporan where upper(kode)=upper(trim(?)) and nim_nip=trim(?)",
                        (kode, nim_nip)).fetchone()
    return dict(b) if b else None


def laporan_milik(nim_nip: str) -> pd.DataFrame:
    with koneksi() as con:
        return pd.read_sql_query(
            "select kode, waktu_lapor, gedung, ruangan, kategori, prioritas, status from laporan "
            "where nim_nip=? order by id desc", con, params=(nim_nip.strip(),))


def ambil_foto(laporan_id: int) -> bytes | None:
    with koneksi() as con:
        b = con.execute("select data from foto where laporan_id=?", (laporan_id,)).fetchone()
    return b[0] if b else None


def riwayat(laporan_id: int) -> list[dict]:
    with koneksi() as con:
        return [dict(b) for b in con.execute(
            "select * from riwayat where laporan_id=? order by waktu, id", (laporan_id,)).fetchall()]


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------

def semua_laporan() -> pd.DataFrame:
    with koneksi() as con:
        df = pd.read_sql_query(f"select {', '.join(KOLOM_LAPORAN)} from laporan order by id desc", con)
    return df


def jalankan_aksi(laporan_id: int, aksi: str, data: dict | None = None, waktu: datetime | None = None) -> dict:
    data = data or {}
    lap = ambil_laporan(laporan_id)
    if not lap:
        raise L.GalatValidasi("Laporan tidak ditemukan.")
    status_baru = L.cek_aksi(lap, aksi, data)
    waktu = waktu or sekarang()
    t = _iso(waktu)
    with koneksi() as con:
        if aksi == "terima":
            con.execute("update laporan set status=?, waktu_diterima=? where id=?", (status_baru, t, laporan_id))
            _catat(con, laporan_id, waktu, "terima", "Laporan diterima", "Laporan diverifikasi oleh admin.")
        elif aksi == "tolak":
            alasan = data["alasan_tolak"].strip()
            con.execute("update laporan set status=?, alasan_tolak=? where id=?", (status_baru, alasan, laporan_id))
            _catat(con, laporan_id, waktu, "tolak", "Laporan ditolak", alasan)
        elif aksi == "jadwal":
            tgl = data["jadwal_tanggal"]
            tgl = tgl.isoformat() if isinstance(tgl, date) else str(tgl)
            con.execute("update laporan set jadwal_tanggal=?, teknisi=?, catatan_teknis=? where id=?",
                        (tgl, data["teknisi"].strip(), data["catatan_teknis"].strip(), laporan_id))
            judul = "Jadwal perbaikan diubah" if lap.get("jadwal_tanggal") else "Jadwal perbaikan ditetapkan"
            _catat(con, laporan_id, waktu, "jadwal", judul,
                   f"{tgl} oleh {data['teknisi'].strip()}. {data['catatan_teknis'].strip()}")
        elif aksi == "mulai":
            con.execute("update laporan set status=?, waktu_mulai=? where id=?", (status_baru, t, laporan_id))
            _catat(con, laporan_id, waktu, "mulai", "Perbaikan dimulai", lap.get("teknisi"))
        elif aksi == "selesai":
            biaya = data.get("biaya")
            con.execute("update laporan set status=?, waktu_selesai=?, catatan_selesai=?, biaya=? where id=?",
                        (status_baru, t, data["catatan_selesai"].strip(),
                         int(biaya) if biaya not in (None, "") else None, laporan_id))
            _catat(con, laporan_id, waktu, "selesai", "Perbaikan selesai", data["catatan_selesai"].strip())
    return ambil_laporan(laporan_id)


def hapus_sumber(sumber: str) -> int:
    with koneksi() as con:
        return con.execute("delete from laporan where sumber=?", (sumber,)).rowcount


def jumlah_per_sumber() -> dict:
    with koneksi() as con:
        return {b[0]: b[1] for b in con.execute("select sumber, count(*) from laporan group by sumber")}


def simpan_mentah(baris: dict, riwayat_baris: list[tuple]) -> int:
    """Simpan satu laporan apa adanya (dipakai data contoh & impor). Kembalikan id."""
    kolom = [k for k in KOLOM_LAPORAN if k not in ("id", "kode") and k in baris]
    with koneksi() as con:
        cur = con.execute(f"insert into laporan ({', '.join(kolom)}) values ({', '.join('?' * len(kolom))})",
                          [baris[k] for k in kolom])
        lid = cur.lastrowid
        con.execute("update laporan set kode=? where id=?", (baris.get("kode") or L.kode_laporan(lid), lid))
        for waktu, tipe, judul, ket in riwayat_baris:
            _catat(con, lid, waktu, tipe, judul, ket)
    return lid
