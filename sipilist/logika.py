"""Tahap PROSES SIPILIST: validasi, perhitungan prioritas, dan aturan alur status.

Semua fungsi di sini murni (tidak menyentuh database atau tampilan) sehingga mudah diuji.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from . import config as K


class GalatValidasi(ValueError):
    """Isian tidak memenuhi aturan. Pesannya siap ditampilkan ke pengguna."""


# ---------------------------------------------------------------------------
# Validasi input laporan
# ---------------------------------------------------------------------------

def validasi_laporan(d: dict) -> list[str]:
    """Kembalikan daftar kesalahan isian (kosong berarti valid)."""
    galat = []
    nama = (d.get("nama_pelapor") or "").strip()
    nim = (d.get("nim_nip") or "").strip()
    if len(nama) < 3:
        galat.append("Nama pelapor minimal 3 huruf.")
    if not re.fullmatch(r"\d{8,18}", nim):
        galat.append("NIM/NIP harus berupa 8–18 digit angka.")
    if d.get("peran") not in K.PERAN:
        galat.append("Pilih peran pelapor.")
    if not (d.get("gedung") or "").strip():
        galat.append("Pilih gedung.")
    if not (d.get("ruangan") or "").strip():
        galat.append("Isi nama/nomor ruangan.")
    if d.get("kategori") not in K.KATEGORI:
        galat.append("Pilih kategori kerusakan.")
    if d.get("urgensi") not in K.URGENSI:
        galat.append("Pilih tingkat urgensi.")
    desk = (d.get("deskripsi") or "").strip()
    if len(desk) < 20:
        galat.append(f"Deskripsi minimal 20 karakter (sekarang {len(desk)}).")
    if len(desk) > 2000:
        galat.append("Deskripsi maksimal 2000 karakter.")
    unit = d.get("jumlah_unit", 1)
    if not isinstance(unit, int) or unit < 1 or unit > 500:
        galat.append("Jumlah unit rusak harus 1–500.")
    return galat


# ---------------------------------------------------------------------------
# Prioritas
# ---------------------------------------------------------------------------

@dataclass
class HasilPrioritas:
    skor: int
    tingkat: str
    target_hari: int
    rincian: list[tuple[str, int]] = field(default_factory=list)


def _cari_kata(teks: str, daftar: list[str]) -> list[str]:
    t = teks.lower()
    return [k for k in daftar if k in t]


def hitung_prioritas(kategori: str, urgensi: str, deskripsi: str,
                     jumlah_unit: int = 1, ganggu_kbm: bool = False) -> HasilPrioritas:
    """Skor = bobot kategori + urgensi pelapor + kata kunci + dampak.

    Hasilnya dipetakan ke tingkat Darurat/Tinggi/Sedang/Rendah beserta target hari kerja.
    """
    rincian: list[tuple[str, int]] = []
    bobot = K.KATEGORI.get(kategori, {"bobot": 1})["bobot"]
    rincian.append((f"Bobot kategori {kategori}", bobot))
    rincian.append((f"Urgensi menurut pelapor: {urgensi}", K.URGENSI.get(urgensi, 0)))

    bahaya = _cari_kata(deskripsi, K.KATA_BAHAYA)
    if bahaya:
        rincian.append((f"Kata tanda bahaya: {', '.join(bahaya[:3])}", 3))
    rusak = _cari_kata(deskripsi, K.KATA_RUSAK)
    if rusak:
        rincian.append((f"Kata tanda kerusakan: {', '.join(rusak[:3])}", 1))
    if jumlah_unit >= 3:
        rincian.append((f"{jumlah_unit} unit terdampak (≥3)", 1))
    if ganggu_kbm:
        rincian.append(("Mengganggu kegiatan belajar-mengajar", 1))

    skor = sum(n for _, n in rincian)
    for minimum, nama, hari in K.TINGKAT_PRIORITAS:
        if skor >= minimum:
            return HasilPrioritas(skor, nama, hari, rincian)
    raise AssertionError("tidak terjangkau")  # pragma: no cover


def tambah_hari_kerja(mulai: date, hari: int) -> date:
    """Tanggal setelah `hari` hari kerja (Senin–Jumat) dari `mulai`."""
    d = mulai
    sisa = hari
    while sisa > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            sisa -= 1
    return d


def kode_laporan(id_: int) -> str:
    return f"SPL-{id_:04d}"


# ---------------------------------------------------------------------------
# Alur status (sama dengan trigger laporan_sebelum_ubah di versi Supabase)
# ---------------------------------------------------------------------------

AKSI = {
    "terima": (K.MENUNGGU, K.DITERIMA),
    "tolak": (K.MENUNGGU, K.DITOLAK),
    "mulai": (K.DITERIMA, K.SEDANG),
    "selesai": (K.SEDANG, K.SELESAI),
}


def aksi_tersedia(lap: dict) -> list[str]:
    status = lap["status"]
    aksi = [a for a, (dari, _) in AKSI.items() if dari == status]
    if status == K.DITERIMA:
        aksi.insert(0, "jadwal")
    return aksi


def cek_aksi(lap: dict, aksi: str, data: dict | None = None) -> str:
    """Periksa apakah aksi boleh dilakukan. Kembalikan status baru, atau lempar GalatValidasi."""
    data = data or {}
    if aksi == "jadwal":
        if lap["status"] != K.DITERIMA:
            raise GalatValidasi("Jadwal hanya bisa diatur untuk laporan berstatus Diterima.")
        tgl = data.get("jadwal_tanggal")
        if not tgl:
            raise GalatValidasi("Tanggal perbaikan wajib diisi.")
        if isinstance(tgl, str):
            tgl = date.fromisoformat(tgl)
        tgl_lapor = _ke_tanggal(lap["waktu_lapor"])
        if tgl < tgl_lapor:
            raise GalatValidasi("Tanggal perbaikan tidak boleh sebelum tanggal laporan.")
        if not (data.get("teknisi") or "").strip():
            raise GalatValidasi("Pilih tim teknisi.")
        if len((data.get("catatan_teknis") or "").strip()) < 5:
            raise GalatValidasi("Catatan teknis minimal 5 karakter.")
        return K.DITERIMA

    if aksi not in AKSI:
        raise GalatValidasi(f"Aksi tidak dikenal: {aksi}")
    dari, ke = AKSI[aksi]
    if lap["status"] != dari:
        raise GalatValidasi(f"Aksi '{aksi}' hanya untuk laporan berstatus {dari} (sekarang {lap['status']}).")
    if aksi == "tolak" and len((data.get("alasan_tolak") or "").strip()) < 5:
        raise GalatValidasi("Alasan penolakan wajib diisi (minimal 5 karakter).")
    if aksi == "mulai" and kosong(lap.get("jadwal_tanggal")):
        raise GalatValidasi("Atur jadwal perbaikan terlebih dahulu sebelum memulai perbaikan.")
    if aksi == "selesai" and len((data.get("catatan_selesai") or "").strip()) < 5:
        raise GalatValidasi("Catatan hasil perbaikan wajib diisi (minimal 5 karakter).")
    return ke


def kosong(v) -> bool:
    """True untuk None, string kosong, atau NaN (nilai kosong dari pandas)."""
    return v is None or (isinstance(v, float) and v != v) or (isinstance(v, str) and not v.strip())


def _ke_tanggal(v) -> date:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return datetime.fromisoformat(str(v)).date()


def terlambat(lap: dict, hari_ini: date | None = None) -> bool:
    """Laporan aktif yang melewati target penyelesaian."""
    if lap["status"] not in K.STATUS_AKTIF or kosong(lap.get("target_selesai")):
        return False
    return (hari_ini or date.today()) > _ke_tanggal(lap["target_selesai"])


def lama_perbaikan_hari(lap: dict) -> float | None:
    """Lama dari laporan masuk sampai selesai diperbaiki, dalam hari."""
    if kosong(lap.get("waktu_selesai")):
        return None
    a = datetime.fromisoformat(str(lap["waktu_lapor"]))
    b = datetime.fromisoformat(str(lap["waktu_selesai"]))
    return round((b - a).total_seconds() / 86400, 1)


# ---------------------------------------------------------------------------
# Normalisasi kategori (untuk impor data nyata dari pengelola gedung)
# ---------------------------------------------------------------------------

_PETA_KATEGORI = [
    (("ac", "a/c", "pendingin", "tata udara", "freon", "kompresor", "split"), "Tata Udara (AC)"),
    (("lampu", "listrik", "stop kontak", "stopkontak", "saklar", "mcb", "kabel", "penerangan", "neon", "led"),
     "Kelistrikan & Pencahayaan"),
    (("pipa", "toilet", "wc", "kloset", "wastafel", "keran", "kran", "air", "saluran", "plumbing", "sanitasi",
      "urinoir", "shower"), "Plumbing & Sanitasi"),
    (("struktur", "balok", "kolom", "pelat", "beton", "fondasi", "pondasi"), "Struktur (Balok, Kolom, Pelat)"),
    (("plafon", "dinding", "lantai", "keramik", "cat", "atap", "genteng", "arsitektur", "tembok"),
     "Arsitektur (Dinding, Lantai, Plafon)"),
    (("pintu", "jendela", "kaca", "kunci", "engsel", "meja", "kursi", "lemari", "furnitur", "mebel", "papan tulis"),
     "Pintu, Jendela & Furnitur"),
]


def normalisasi_kategori(teks: str, cadangan: str = "") -> str | None:
    """Cocokkan teks bebas (mis. 'AC Split', 'Lampu TL') ke salah satu KATEGORI.

    `cadangan` (biasanya deskripsi) dipakai bila `teks` tidak cocok. None bila tidak dikenali.
    """
    for sumber in (teks or "", cadangan or ""):
        s = sumber.strip()
        if s in K.KATEGORI:
            return s
        rendah = f" {s.lower()} "
        for kata_kata, kategori in _PETA_KATEGORI:
            for kata in kata_kata:
                pola = r"(?<![a-z])" + re.escape(kata) + r"(?![a-z])"
                if re.search(pola, rendah):
                    return kategori
    return None
