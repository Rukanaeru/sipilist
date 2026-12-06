import os
import tempfile
from datetime import date, datetime

import pandas as pd
import pytest

os.environ["SIPILIST_DB"] = os.path.join(tempfile.mkdtemp(), "uji.db")

from sipilist import config as K, db, impor, logika as L  # noqa: E402

LAPORAN_SAH = {
    "nama_pelapor": "Andi Pratama", "nim_nip": "1525425099", "peran": "Mahasiswa",
    "gedung": K.GEDUNG[0], "lantai": "2", "ruangan": "201", "kategori": "Tata Udara (AC)",
    "urgensi": "Sedang", "deskripsi": "AC tidak dingin sejak pagi, kelas jadi panas.", "jumlah_unit": 1,
}


@pytest.fixture(autouse=True)
def db_baru():
    if os.path.exists(db.DB_PATH):
        os.remove(db.DB_PATH)
    db.siapkan(isi_contoh=False)


def test_validasi_menolak_isian_buruk():
    g = L.validasi_laporan({**LAPORAN_SAH, "nim_nip": "12ab", "deskripsi": "pendek"})
    assert any("NIM" in x for x in g) and any("Deskripsi" in x for x in g)
    assert L.validasi_laporan(LAPORAN_SAH) == []


def test_prioritas_darurat_untuk_percikan_api():
    p = L.hitung_prioritas("Kelistrikan & Pencahayaan", "Tinggi", "Ada percikan api dari stop kontak", 1, True)
    assert p.tingkat == "Darurat" and p.target_hari == 1 and p.skor == 3 + 2 + 3 + 1


def test_prioritas_rendah_untuk_furnitur():
    p = L.hitung_prioritas("Pintu, Jendela & Furnitur", "Rendah", "Kursinya agak goyang sedikit saja", 1, False)
    assert p.tingkat == "Rendah" and p.target_hari == 14


def test_hari_kerja_melewati_akhir_pekan():
    assert L.tambah_hari_kerja(date(2026, 12, 4), 1) == date(2026, 12, 7)  # Jumat → Senin


def test_alur_status_lengkap():
    lap = db.buat_laporan(LAPORAN_SAH, waktu=datetime(2026, 12, 1, 9, 0))
    assert lap["kode"] == "SPL-0001" and lap["status"] == K.MENUNGGU
    with pytest.raises(L.GalatValidasi):
        db.jalankan_aksi(lap["id"], "mulai")  # belum diterima
    with pytest.raises(L.GalatValidasi):
        db.jalankan_aksi(lap["id"], "tolak", {"alasan_tolak": ""})  # alasan wajib
    db.jalankan_aksi(lap["id"], "terima", waktu=datetime(2026, 12, 1, 10, 0))
    with pytest.raises(L.GalatValidasi):
        db.jalankan_aksi(lap["id"], "mulai")  # belum ada jadwal
    with pytest.raises(L.GalatValidasi):
        db.jalankan_aksi(lap["id"], "jadwal", {"jadwal_tanggal": date(2026, 11, 1), "teknisi": "Tim MEP",
                                               "catatan_teknis": "cek freon"})  # sebelum tanggal lapor
    db.jalankan_aksi(lap["id"], "jadwal", {"jadwal_tanggal": date(2026, 12, 2), "teknisi": "Tim MEP",
                                           "catatan_teknis": "Cek freon dan kompresor"},
                    waktu=datetime(2026, 12, 1, 11, 0))
    db.jalankan_aksi(lap["id"], "mulai", waktu=datetime(2026, 12, 2, 8, 0))
    with pytest.raises(L.GalatValidasi):
        db.jalankan_aksi(lap["id"], "selesai", {"catatan_selesai": ""})
    akhir = db.jalankan_aksi(lap["id"], "selesai", {"catatan_selesai": "Freon diisi ulang", "biaya": 250000},
                             waktu=datetime(2026, 12, 3, 9, 0))
    assert akhir["status"] == K.SELESAI and akhir["biaya"] == 250000
    assert L.lama_perbaikan_hari(akhir) == 2.0
    assert [r["tipe"] for r in db.riwayat(lap["id"])] == ["kirim", "terima", "jadwal", "mulai", "selesai"]
    with pytest.raises(L.GalatValidasi):
        db.jalankan_aksi(lap["id"], "terima")  # status final


def test_lacak_butuh_kode_dan_nim_yang_cocok():
    lap = db.buat_laporan(LAPORAN_SAH)
    assert db.lacak(lap["kode"], "1525425099")["id"] == lap["id"]
    assert db.lacak(lap["kode"].lower(), "1525425099") is not None
    assert db.lacak(lap["kode"], "1111111111") is None


def test_batas_harian_dan_duplikat():
    for _ in range(K.BATAS_LAPORAN_HARIAN):
        db.buat_laporan(LAPORAN_SAH)
    with pytest.raises(L.GalatValidasi, match="Batas"):
        db.buat_laporan(LAPORAN_SAH)
    assert len(db.cari_duplikat(K.GEDUNG[0], " 201 ", "Tata Udara (AC)")) == K.BATAS_LAPORAN_HARIAN


def test_normalisasi_kategori():
    assert L.normalisasi_kategori("AC Split") == "Tata Udara (AC)"
    assert L.normalisasi_kategori("Lampu TL") == "Kelistrikan & Pencahayaan"
    assert L.normalisasi_kategori("", "kloset mampet") == "Plumbing & Sanitasi"
    assert L.normalisasi_kategori("Kaca jendela") == "Pintu, Jendela & Furnitur"
    assert L.normalisasi_kategori("cat") == "Arsitektur (Dinding, Lantai, Plafon)"
    assert L.normalisasi_kategori("cctv") is None
    # "ac" tidak boleh cocok di tengah kata seperti "kaca"
    assert L.normalisasi_kategori("kaca") == "Pintu, Jendela & Furnitur"


def test_impor_data_nyata():
    df = pd.DataFrame({
        "Tanggal": ["03/11/2026", "2026-11-04 10:00", "", "05/11/2026"],
        "Gedung": ["Gedung Teknik Sipil"] * 4,
        "Ruang": ["201", "Toilet Lt. 1", "301", "302"],
        "Jenis Kerusakan": ["AC", "Kloset", "Lampu", "CCTV"],
        "Keterangan": ["tidak dingin", "mampet", "mati", "kamera mati"],
        "Status": ["Selesai", "Proses", "Selesai", "Selesai"],
        "Tanggal Selesai": ["05/11/2026", "", "", ""],
    })
    h = impor.impor_dataframe(df)
    assert h["masuk"] == 2 and len(h["dilewati"]) == 2
    data = db.semua_laporan().sort_values("id")
    assert list(data["kategori"]) == ["Tata Udara (AC)", "Plumbing & Sanitasi"]
    assert list(data["status"]) == [K.SELESAI, K.SEDANG]
    assert data.iloc[0]["waktu_lapor"].startswith("2026-11-03")


def test_data_contoh_dan_ekspor():
    from sipilist.contoh import buat_data_contoh
    buat_data_contoh(40)
    df = impor.ekspor_df()
    assert len(df) == 40 and set(df["status"]) <= set(K.STATUS)
    assert list(df["waktu_lapor"]) == sorted(df["waktu_lapor"])
    assert len(impor.ke_excel(df)) > 1000
    assert db.hapus_sumber("contoh") == 40
