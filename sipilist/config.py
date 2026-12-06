"""Pengaturan SIPILIST. Ubah daftar di file ini sesuai kondisi gedung."""

NAMA_APLIKASI = "SIPILIST"
KEPANJANGAN = "Sistem Informasi Pemeliharaan & Pelaporan Kerusakan Gedung"

KELOMPOK = "Kelompok 2"
ANGGOTA = [
    ("Rhenzo Novriansyah Fachri", "1525425020"),
    ("Ruben Chrisavril Fortessimo Purba", "1525425025"),
    ("Faris Hidayatulloh", "1525425034"),
    ("Muhammad Sayyid Al Aziz", "1525425054"),
    ("Sardias Pangondian Sianipar", "1525425056"),
]
MATA_KULIAH = "Data Raya"
INSTANSI = "Fakultas Teknik, Universitas Negeri Jakarta"

GEDUNG = [
    "Gedung Teknik Sipil",
    "Gedung Laboratorium Teknik Sipil",
    "Gedung Dekanat Fakultas Teknik",
    "Gedung Teknik Elektro",
    "Gedung Teknik Mesin",
]

PERAN = ["Mahasiswa", "Dosen", "Tenaga Kependidikan", "Lainnya"]

# Status laporan: teksnya sama persis dengan versi React + Supabase.
MENUNGGU = "Menunggu Tinjauan"
DITERIMA = "Laporan Diterima"
DITOLAK = "Laporan Ditolak"
SEDANG = "Sedang Perbaikan"
SELESAI = "Sudah Diperbaiki"
STATUS = [MENUNGGU, DITERIMA, SEDANG, SELESAI, DITOLAK]
STATUS_AKTIF = [MENUNGGU, DITERIMA, SEDANG]

# Kategori + bobot risiko (dipakai saat menghitung prioritas).
# Bobot 3 = berisiko keselamatan, 2 = mengganggu kegiatan, 1 = kenyamanan.
KATEGORI = {
    "Tata Udara (AC)": {"bobot": 2, "ket": "AC bocor, tidak dingin, berisik, mati"},
    "Kelistrikan & Pencahayaan": {"bobot": 3, "ket": "Lampu mati/berkedip, stopkontak, MCB trip"},
    "Plumbing & Sanitasi": {"bobot": 2, "ket": "Pipa bocor, toilet, wastafel, saluran mampet"},
    "Struktur (Balok, Kolom, Pelat)": {"bobot": 3, "ket": "Retak struktural, lendutan, beton terkelupas"},
    "Arsitektur (Dinding, Lantai, Plafon)": {"bobot": 1, "ket": "Plafon rusak, dinding retak rambut, keramik lepas"},
    "Pintu, Jendela & Furnitur": {"bobot": 1, "ket": "Engsel, kunci, kaca, meja, kursi"},
}

# Nama pendek untuk label grafik.
SINGKAT = {
    "Tata Udara (AC)": "AC",
    "Kelistrikan & Pencahayaan": "Listrik & lampu",
    "Plumbing & Sanitasi": "Plumbing",
    "Struktur (Balok, Kolom, Pelat)": "Struktur",
    "Arsitektur (Dinding, Lantai, Plafon)": "Arsitektur",
    "Pintu, Jendela & Furnitur": "Pintu & furnitur",
}

URGENSI = {"Rendah": 0, "Sedang": 1, "Tinggi": 2}

# Kata kunci di deskripsi yang menandakan bahaya (+3) atau kerusakan nyata (+1).
KATA_BAHAYA = [
    "korslet", "konslet", "korsleting", "percikan", "asap", "terbakar", "gosong", "kesetrum",
    "tersetrum", "nyetrum", "runtuh", "ambruk", "jebol", "banjir", "air masuk ke panel",
    "kabel terkelupas", "retak lebar", "melendut", "hampir jatuh",
]
KATA_RUSAK = [
    "bocor", "mati", "tidak dingin", "tidak menyala", "berkedip", "berisik", "rusak", "macet",
    "pecah", "mampet", "tersumbat", "retak", "lepas", "patah", "menetes", "rembes",
]

# Tingkat prioritas: (skor minimum, nama, target hari kerja penyelesaian)
TINGKAT_PRIORITAS = [
    (8, "Darurat", 1),
    (5, "Tinggi", 3),
    (3, "Sedang", 7),
    (0, "Rendah", 14),
]
URUTAN_PRIORITAS = ["Darurat", "Tinggi", "Sedang", "Rendah"]

ALASAN_TOLAK = [
    "Laporan duplikat",
    "Bukan kerusakan fasilitas",
    "Foto/bukti kurang jelas",
    "Di luar wilayah pengelolaan gedung",
    "Lainnya",
]

TEKNISI = ["Tim MEP (Listrik & AC)", "Tim Plumbing", "Tim Sipil & Arsitektur", "Tim Furnitur", "Vendor Luar"]

# Batas laporan per pelapor (NIM/NIP) per hari, mencegah spam.
BATAS_LAPORAN_HARIAN = 10
