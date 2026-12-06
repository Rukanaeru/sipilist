"""Data CONTOH untuk demo (bukan data nyata). Ditandai sumber='contoh' dan bisa dihapus admin."""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from . import config as K
from . import db
from . import logika as L

DESKRIPSI = {
    "Tata Udara (AC)": [
        "AC di ruang kelas tidak dingin sama sekali walaupun sudah disetel 18 derajat sejak pagi.",
        "Unit AC bocor dan air menetes ke lantai dekat meja dosen, lantai jadi licin.",
        "AC berisik sekali saat menyala, suaranya mengganggu perkuliahan di kelas.",
        "AC mati total, remote sudah diganti baterai tetapi unit tetap tidak menyala.",
        "AC bocor dan air menetes ke dekat stop kontak, takut korslet.",
    ],
    "Kelistrikan & Pencahayaan": [
        "Dua lampu TL di bagian belakang kelas mati sehingga ruangan gelap saat sore.",
        "Lampu berkedip terus sejak minggu lalu, membuat mata cepat lelah saat membaca.",
        "Stop kontak di dinding samping tidak menyala, laptop mahasiswa tidak bisa diisi daya.",
        "Ada percikan api dan bau gosong dari stop kontak dekat proyektor.",
        "MCB di panel lantai sering trip sehingga listrik satu lantai padam berulang kali.",
        "Lampu koridor mati semua, koridor gelap total pada malam hari.",
    ],
    "Plumbing & Sanitasi": [
        "Keran wastafel di toilet pria bocor terus, air terbuang dan lantai basah.",
        "Kloset di toilet wanita mampet dan tidak bisa disiram sejak kemarin.",
        "Pipa di bawah wastafel rembes, ada genangan air di lantai toilet.",
        "Saluran air di depan toilet tersumbat, air meluap saat hujan deras.",
    ],
    "Struktur (Balok, Kolom, Pelat)": [
        "Terlihat retak pada balok di atas pintu masuk ruang kelas, panjangnya sekitar 40 cm.",
        "Beton kolom di koridor terkelupas sampai tulangan besinya terlihat berkarat.",
        "Retak lebar pada pelat lantai dekat tangga, retaknya terasa bertambah panjang.",
    ],
    "Arsitektur (Dinding, Lantai, Plafon)": [
        "Plafon gypsum di pojok ruangan rusak dan berlubang akibat rembesan air hujan.",
        "Keramik lantai depan papan tulis lepas dan pecah, berbahaya kalau tersandung.",
        "Cat dinding mengelupas dan ada noda rembes di dinding sisi luar ruangan.",
        "Plafon koridor jebol sebagian setelah hujan deras kemarin sore.",
    ],
    "Pintu, Jendela & Furnitur": [
        "Engsel pintu ruang kelas lepas sehingga pintu tidak bisa ditutup rapat.",
        "Kunci pintu laboratorium macet, pintu susah dibuka dari luar.",
        "Kaca jendela retak di sisi kanan kelas, khawatir pecah kalau tertiup angin.",
        "Lima kursi kuliah patah sandarannya dan tidak layak dipakai.",
    ],
}
# Proporsi kategori: AC & lampu paling sering (sesuai fokus SIPILIST pada fasilitas interior).
BOBOT_KATEGORI = [30, 28, 15, 5, 12, 10]
NAMA = ["Andi Pratama", "Siti Rahma", "Budi Santoso", "Dewi Lestari", "Rizky Maulana", "Nur Aisyah",
        "Fajar Nugroho", "Putri Ayu", "Hendra Wijaya", "Intan Permata", "Yoga Saputra", "Laras Wulandari"]
RUANG = ["101", "102", "103", "201", "202", "203", "204", "301", "302", "Lab Beton", "Lab Tanah",
         "Toilet Lt. 1", "Toilet Lt. 2", "Koridor Lt. 2", "Ruang Dosen", "Studio Gambar"]


def buat_data_contoh(jumlah: int = 60, seed: int = 2026) -> int:
    rng = random.Random(seed)
    kini = db.sekarang()
    awal = kini - timedelta(days=95)
    kategori_list = list(K.KATEGORI)
    hasil = []
    for _ in range(jumlah):
        kat = rng.choices(kategori_list, BOBOT_KATEGORI)[0]
        desk = rng.choice(DESKRIPSI[kat])
        waktu = awal + timedelta(days=rng.uniform(0, 95))
        waktu = waktu.replace(hour=rng.randint(7, 17), minute=rng.randint(0, 59), second=0, microsecond=0)
        urg = rng.choices(["Rendah", "Sedang", "Tinggi"], [25, 50, 25])[0]
        unit = rng.choices([1, 2, 3, 5], [55, 20, 15, 10])[0]
        kbm = rng.random() < 0.4
        p = L.hitung_prioritas(kat, urg, desk, unit, kbm)
        ruang = rng.choice(RUANG)
        lantai = ruang[0] if ruang[0].isdigit() else ("2" if "Lt. 2" in ruang else "1")
        nama = rng.choice(NAMA)
        baris = {
            "waktu_lapor": db._iso(waktu), "nama_pelapor": nama,
            "nim_nip": "99990000" + f"{NAMA.index(nama):02d}", "peran": rng.choices(K.PERAN[:3], [80, 12, 8])[0],
            "gedung": rng.choices(K.GEDUNG, [40, 20, 15, 15, 10])[0], "lantai": lantai, "ruangan": ruang,
            "kategori": kat, "deskripsi": desk, "urgensi": urg, "jumlah_unit": unit, "ganggu_kbm": int(kbm),
            "skor_prioritas": p.skor, "prioritas": p.tingkat,
            "target_selesai": L.tambah_hari_kerja(waktu.date(), p.target_hari).isoformat(),
            "status": K.MENUNGGU, "sumber": "contoh", "ada_foto": 0,
        }
        rw = [(waktu, "kirim", "Laporan dikirim", f"Prioritas {p.tingkat} (skor {p.skor}).")]
        umur = (kini - waktu).days
        # Semakin lama laporan, semakin jauh alurnya. Prioritas tinggi diproses lebih cepat.
        cepat = {"Darurat": 0.3, "Tinggi": 0.6, "Sedang": 1.0, "Rendah": 1.6}[p.tingkat]
        t = waktu
        if umur >= 1 or rng.random() < 0.3:
            if rng.random() < 0.08:
                alasan = rng.choice(["Laporan duplikat", "Foto/bukti kurang jelas"])
                t += timedelta(hours=rng.uniform(2, 30))
                baris.update(status=K.DITOLAK, alasan_tolak=alasan)
                rw.append((t, "tolak", "Laporan ditolak", alasan))
            else:
                t += timedelta(hours=rng.uniform(1, 24) * cepat)
                baris.update(status=K.DITERIMA, waktu_diterima=db._iso(t))
                rw.append((t, "terima", "Laporan diterima", "Laporan diverifikasi oleh admin."))
                tim = {"Tata Udara (AC)": 0, "Kelistrikan & Pencahayaan": 0, "Plumbing & Sanitasi": 1,
                       "Pintu, Jendela & Furnitur": 3}.get(kat, 2)
                jadwal = (t + timedelta(days=rng.uniform(0.5, 4) * cepat)).date()
                if (kini - t).days >= 1 or rng.random() < 0.5:
                    baris.update(jadwal_tanggal=jadwal.isoformat(), teknisi=K.TEKNISI[tim],
                                 catatan_teknis="Pengecekan di lokasi dan penggantian komponen bila perlu.")
                    rw.append((t + timedelta(hours=1), "jadwal", "Jadwal perbaikan ditetapkan",
                               f"{jadwal.isoformat()} oleh {K.TEKNISI[tim]}."))
                    mulai = datetime.combine(jadwal, datetime.min.time()).replace(hour=rng.randint(8, 13))
                    if mulai < kini:
                        baris.update(status=K.SEDANG, waktu_mulai=db._iso(mulai))
                        rw.append((mulai, "mulai", "Perbaikan dimulai", K.TEKNISI[tim]))
                        selesai = mulai + timedelta(hours=rng.uniform(2, 60) * cepat)
                        if selesai < kini and rng.random() < 0.9:
                            biaya = rng.choice([0, 0, 75000, 150000, 250000, 450000, 1200000])
                            baris.update(status=K.SELESAI, waktu_selesai=db._iso(selesai),
                                         catatan_selesai="Perbaikan selesai dan sudah dicek berfungsi normal.",
                                         biaya=biaya)
                            rw.append((selesai, "selesai", "Perbaikan selesai", "Sudah dicek berfungsi normal."))
        hasil.append((baris, rw))
    # Simpan berurutan waktu agar kode SPL-xxxx ikut urutan waktu laporan.
    for baris, rw in sorted(hasil, key=lambda x: x[0]["waktu_lapor"]):
        db.simpan_mentah(baris, rw)
    return jumlah
