"""Halaman Admin: masuk, dasbor, kelola laporan, impor/ekspor, dan data."""

from __future__ import annotations

import hmac
import os
from datetime import date, timedelta

import altair as alt
import pandas as pd
import streamlit as st

from . import config as K
from . import db, impor
from . import logika as L
from .ui import detail_laporan, rupiah, tabel_ringkas

SANDI_DEMO = "sipilist2026"


def _sandi_admin() -> tuple[str, bool]:
    """Kata sandi admin dari Secrets Streamlit / variabel lingkungan. Kembalikan (sandi, mode_demo)."""
    try:
        s = st.secrets.get("ADMIN_PASSWORD")
    except Exception:
        s = None
    s = s or os.environ.get("SIPILIST_ADMIN_PASSWORD")
    return (s, False) if s else (SANDI_DEMO, True)


def _masuk() -> bool:
    if st.session_state.get("admin"):
        return True
    st.title("Masuk sebagai admin")
    sandi, demo = _sandi_admin()
    with st.form("form_admin"):
        isian = st.text_input("Kata sandi admin", type="password")
        if st.form_submit_button("Masuk", type="primary", icon=":material/login:"):
            if hmac.compare_digest(isian.encode(), sandi.encode()):
                st.session_state["admin"] = True
                st.rerun()
            st.error("Kata sandi salah.")
    if demo:
        st.info(f"**Mode demo:** kata sandi admin adalah `{SANDI_DEMO}`. Ganti dengan mengisi `ADMIN_PASSWORD` "
                "di Secrets Streamlit sebelum aplikasi dipakai sungguhan.", icon=":material/key:")
    return False


# ---------------------------------------------------------------------------
# Dasbor
# ---------------------------------------------------------------------------

def _siapkan_df() -> pd.DataFrame:
    df = db.semua_laporan()
    if df.empty:
        return df
    df["waktu"] = pd.to_datetime(df["waktu_lapor"])
    rec = df.to_dict("records")
    df["lama_hari"] = [L.lama_perbaikan_hari(r) for r in rec]
    df["terlambat"] = [L.terlambat(r) for r in rec]
    return df


def _batang(nilai: pd.Series, warna: str, judul: str, fmt: str = "d"):
    """Grafik batang mendatar, diurutkan dari nilai terbesar, dengan angka di ujung batang."""
    d = nilai.rename("nilai").rename_axis("label").reset_index()
    tinggi = 34 * len(d) + 30
    dasar = alt.Chart(d).encode(
        y=alt.Y("label:N", sort="-x", title=None, axis=alt.Axis(labelLimit=200)),
        x=alt.X("nilai:Q", title=judul, axis=alt.Axis(format=fmt, tickMinStep=1 if fmt == "d" else 0.5)),
        tooltip=[alt.Tooltip("label:N", title=""), alt.Tooltip("nilai:Q", title=judul, format=fmt)])
    grafik = dasar.mark_bar(color=warna, cornerRadiusEnd=3) + dasar.mark_text(
        align="left", dx=4, color="#334155").encode(text=alt.Text("nilai:Q", format=fmt))
    st.altair_chart(grafik.properties(height=tinggi), use_container_width=True)


def _dasbor(df: pd.DataFrame):
    if df.empty:
        st.info("Belum ada laporan.")
        return
    with st.expander("Saring data", icon=":material/filter_alt:"):
        a, b = st.columns(2)
        awal_def = df["waktu"].min().date()
        rentang = a.date_input("Rentang tanggal laporan", (awal_def, date.today()), format="DD/MM/YYYY",
                               key="dasbor_rentang")
        gedung = b.multiselect("Gedung", sorted(df["gedung"].unique()), key="dasbor_gedung", placeholder="Semua")
    if isinstance(rentang, tuple) and len(rentang) == 2:
        df = df[(df["waktu"].dt.date >= rentang[0]) & (df["waktu"].dt.date <= rentang[1])]
    if gedung:
        df = df[df["gedung"].isin(gedung)]
    if df.empty:
        st.warning("Tidak ada laporan pada saringan ini.")
        return

    selesai = df[df["status"] == K.SELESAI]
    aktif = df[df["status"].isin(K.STATUS_AKTIF)]
    tepat = selesai.apply(lambda r: str(r["waktu_selesai"])[:10] <= str(r["target_selesai"]), axis=1)
    m = st.columns(6)
    m[0].metric("Total laporan", len(df))
    m[1].metric("Menunggu tinjauan", int((df["status"] == K.MENUNGGU).sum()))
    m[2].metric("Dalam proses", int(df["status"].isin([K.DITERIMA, K.SEDANG]).sum()))
    m[3].metric("Sudah diperbaiki", len(selesai))
    m[4].metric("Melewati target", int(aktif["terlambat"].sum()))
    m[5].metric("Rata-rata perbaikan", f"{selesai['lama_hari'].mean():.1f} hari" if len(selesai) else "-")
    if len(selesai):
        m[5].caption(f"{tepat.mean() * 100:.0f}% selesai tepat waktu")

    singkat = df["kategori"].map(K.SINGKAT)
    a, b = st.columns(2)
    with a.container(border=True):
        st.markdown("**Laporan per kategori**")
        _batang(singkat.value_counts(), "#059669", "Jumlah laporan")
    with b.container(border=True):
        st.markdown("**Laporan per gedung**")
        _batang(df["gedung"].str.replace("Gedung ", "", regex=False).value_counts(), "#0f766e", "Jumlah laporan")

    a, b = st.columns(2)
    with a.container(border=True):
        st.markdown("**Laporan masuk per minggu**")
        mingguan = (df.assign(minggu=df["waktu"].dt.to_period("W-SUN").dt.start_time, kategori=singkat)
                    .groupby(["minggu", "kategori"]).size().rename("jumlah").reset_index())
        grafik = alt.Chart(mingguan).mark_bar().encode(
            x=alt.X("yearmonthdate(minggu):O", title="Minggu mulai", axis=alt.Axis(format="%d %b", labelAngle=-45)),
            y=alt.Y("jumlah:Q", title="Jumlah laporan", axis=alt.Axis(tickMinStep=1)),
            color=alt.Color("kategori:N", title="Kategori", legend=alt.Legend(orient="bottom", columns=3)),
            tooltip=[alt.Tooltip("minggu:T", title="Minggu", format="%d %b %Y"), "kategori:N", "jumlah:Q"])
        st.altair_chart(grafik.properties(height=260), use_container_width=True)
    with b.container(border=True):
        st.markdown("**Rata-rata lama perbaikan per kategori**")
        if len(selesai):
            _batang(selesai.groupby(selesai["kategori"].map(K.SINGKAT))["lama_hari"].mean().round(1),
                    "#d97706", "Hari", ".1f")
        else:
            st.caption("Belum ada laporan yang selesai.")

    a, b = st.columns(2)
    with a.container(border=True):
        st.markdown("**Status laporan**")
        st.dataframe(df["status"].value_counts().reindex(K.STATUS, fill_value=0).rename("Jumlah"),
                     use_container_width=True)
    with b.container(border=True):
        st.markdown("**Prioritas laporan aktif**")
        st.dataframe(aktif["prioritas"].value_counts().reindex(K.URUTAN_PRIORITAS, fill_value=0)
                     .rename("Jumlah"), use_container_width=True)
        st.caption(f"Total biaya perbaikan tercatat: **{rupiah(selesai['biaya'].fillna(0).sum())}**")

    st.subheader("Perlu tindakan")
    urut = {p: i for i, p in enumerate(K.URUTAN_PRIORITAS)}
    perlu = aktif.assign(_u=aktif["prioritas"].map(urut)).sort_values(["terlambat", "_u", "id"],
                                                                         ascending=[False, True, True])
    if perlu.empty:
        st.success("Semua laporan sudah ditangani.")
    else:
        st.caption("Diurutkan: melewati target dulu, lalu prioritas tertinggi, lalu yang paling lama menunggu. "
                   "Proses di tab Kelola Laporan.")
        tabel_ringkas(perlu.head(15))


# ---------------------------------------------------------------------------
# Kelola laporan
# ---------------------------------------------------------------------------

def _form_aksi(lap: dict):
    aksi = L.aksi_tersedia(lap)
    if not aksi:
        st.caption("Laporan ini sudah final. Tidak ada tindakan lanjutan.")
        return
    lid = int(lap["id"])

    def jalankan(nama, data=None, pesan=""):
        try:
            db.jalankan_aksi(lid, nama, data)
        except L.GalatValidasi as e:
            st.error(str(e))
            return
        st.session_state["pesan_admin"] = pesan
        st.rerun()

    if lap["status"] == K.MENUNGGU:
        a, b = st.columns(2)
        with a.container(border=True):
            st.markdown("**Terima laporan**")
            st.caption("Laporan valid. Langkah berikutnya: atur jadwal perbaikan.")
            if st.button("Terima", type="primary", icon=":material/check:", key=f"terima{lid}"):
                jalankan("terima", pesan=f"{lap['kode']} diterima. Atur jadwal perbaikannya.")
        with b.container(border=True):
            st.markdown("**Tolak laporan**")
            alasan = st.selectbox("Alasan", K.ALASAN_TOLAK, key=f"alasan{lid}")
            lain = st.text_input("Keterangan alasan", key=f"alasanlain{lid}",
                                 placeholder="Wajib diisi jika memilih Lainnya")
            if st.button("Tolak", icon=":material/close:", key=f"tolak{lid}"):
                teks = lain.strip() if alasan == "Lainnya" else (alasan + (f". {lain.strip()}" if lain.strip() else ""))
                jalankan("tolak", {"alasan_tolak": teks}, f"{lap['kode']} ditolak.")

    if lap["status"] == K.DITERIMA:
        with st.form(f"jadwal{lid}"):
            st.markdown("**Jadwal perbaikan** (terlihat oleh pelapor)")
            a, b = st.columns(2)
            ada = not L.kosong(lap.get("jadwal_tanggal"))
            tgl = a.date_input("Tanggal perbaikan", date.fromisoformat(lap["jadwal_tanggal"]) if ada
                               else date.today() + timedelta(days=1), format="DD/MM/YYYY")
            tim = b.selectbox("Tim teknisi", K.TEKNISI,
                              index=K.TEKNISI.index(lap["teknisi"]) if lap.get("teknisi") in K.TEKNISI else 0)
            cat = st.text_area("Catatan teknis", value=lap.get("catatan_teknis") or "", height=80,
                               placeholder="mis. Cek tekanan freon dan bersihkan saluran pembuangan.")
            if st.form_submit_button("Simpan jadwal", type="primary", icon=":material/event:"):
                jalankan("jadwal", {"jadwal_tanggal": tgl, "teknisi": tim, "catatan_teknis": cat},
                         f"Jadwal {lap['kode']} disimpan.")
        if st.button("Mulai perbaikan", icon=":material/construction:", key=f"mulai{lid}", disabled=not ada,
                     help=None if ada else "Simpan jadwal dulu"):
            jalankan("mulai", pesan=f"Perbaikan {lap['kode']} dimulai.")

    if lap["status"] == K.SEDANG:
        with st.form(f"selesai{lid}"):
            st.markdown("**Selesaikan perbaikan**")
            cat = st.text_area("Hasil perbaikan", height=80, placeholder="mis. Freon diisi ulang, AC dingin kembali.")
            biaya = st.number_input("Biaya perbaikan (Rp)", min_value=0, step=25000, value=0)
            if st.form_submit_button("Selesaikan", type="primary", icon=":material/task_alt:"):
                jalankan("selesai", {"catatan_selesai": cat, "biaya": biaya}, f"{lap['kode']} selesai diperbaiki.")


def _kelola(df: pd.DataFrame):
    if df.empty:
        st.info("Belum ada laporan.")
        return
    a, b, c, d = st.columns([2, 2, 2, 3])
    status = a.multiselect("Status", K.STATUS, default=K.STATUS_AKTIF, key="kelola_status", placeholder="Semua")
    prio = b.multiselect("Prioritas", K.URUTAN_PRIORITAS, key="kelola_prioritas", placeholder="Semua")
    gedung = c.multiselect("Gedung", sorted(df["gedung"].unique()), key="kelola_gedung", placeholder="Semua")
    cari = d.text_input("Cari kode/ruang/deskripsi", placeholder="mis. SPL-0012 atau bocor", key="kelola_cari")
    f = df
    if status:
        f = f[f["status"].isin(status)]
    if prio:
        f = f[f["prioritas"].isin(prio)]
    if gedung:
        f = f[f["gedung"].isin(gedung)]
    if cari.strip():
        q = cari.strip().lower()
        f = f[f[["kode", "ruangan", "deskripsi", "nama_pelapor"]].apply(
            lambda r: q in " ".join(map(str, r)).lower(), axis=1)]
    st.caption(f"{len(f)} laporan. Klik satu baris untuk memprosesnya.")
    # Kunci tabel ikut isi daftar + status: bila daftar berubah, pilihan baris direset
    # sehingga nomor baris lama tidak menunjuk ke laporan lain.
    sidik = hash(tuple(zip(f["id"], f["status"], f["jadwal_tanggal"].fillna(""))))
    pilih = tabel_ringkas(f, on_select="rerun", selection_mode="single-row", key=f"tabel_kelola_{sidik}",
                          height=min(400, 38 + 35 * max(len(f), 1)))
    baris = pilih.selection.rows if pilih else []
    if baris and baris[0] < len(f):
        st.session_state["kelola_id"] = int(f.iloc[baris[0]]["id"])
    lid = st.session_state.get("kelola_id")
    lap = db.ambil_laporan(lid) if lid else None
    if not lap:
        return
    if lid not in set(f["id"]):
        st.caption(f"Menampilkan laporan terakhir yang diproses ({lap['kode']}). "
                   "Laporan ini tidak termasuk saringan di atas.")
    with st.container(border=True):
        detail_laporan(lap, tampilkan_pelapor=True)
        st.divider()
        st.markdown("#### Tindakan")
        _form_aksi(lap)


# ---------------------------------------------------------------------------
# Impor & ekspor, data
# ---------------------------------------------------------------------------

def _impor_ekspor():
    st.subheader("Ekspor rekap laporan")
    st.caption("Rekap ini juga menjadi data masukan untuk program analisis MapReduce.")
    df = impor.ekspor_df()
    a, b = st.columns(2)
    a.download_button("Unduh CSV", df.to_csv(index=False).encode("utf-8"), "rekap_sipilist.csv", "text/csv",
                      icon=":material/download:", use_container_width=True)
    b.download_button("Unduh Excel", impor.ke_excel(df), "rekap_sipilist.xlsx",
                      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                      icon=":material/table_view:", use_container_width=True)

    st.subheader("Impor data kerusakan dari pengelola gedung")
    st.markdown("Unggah file **CSV atau Excel**. Minimal ada kolom **tanggal** dan **kategori/jenis kerusakan** "
                "(atau keterangan). Nama kolom umum seperti *Tanggal, Gedung, Ruang, Jenis Kerusakan, Keterangan, "
                "Status, Tanggal Selesai, Biaya* dikenali otomatis. Kategori seperti *AC Split* atau *Lampu TL* "
                "dipetakan ke kategori SIPILIST.")
    st.download_button("Unduh templat CSV", impor.templat_csv(), "templat_impor_sipilist.csv", "text/csv",
                       icon=":material/description:")
    berkas = st.file_uploader("File data", type=["csv", "xlsx", "xls"], key="berkas_impor")
    if not berkas:
        return
    try:
        data = impor.baca_file(berkas.name, berkas.getvalue())
    except Exception as e:
        st.error(f"File tidak bisa dibaca: {e}")
        return
    peta = impor.petakan_kolom(data)
    st.markdown(f"**{len(data)} baris** terbaca. Kolom yang dikenali:")
    st.dataframe(pd.DataFrame(list(peta.items()), columns=["Kolom SIPILIST", "Kolom di file"]), hide_index=True)
    st.dataframe(data.head(8), use_container_width=True)
    gedung_bawaan = None
    if "gedung" not in peta:
        gedung_bawaan = st.selectbox("File tidak punya kolom gedung. Pakai gedung:", K.GEDUNG)
    if st.button("Impor data", type="primary", icon=":material/upload:"):
        try:
            h = impor.impor_dataframe(data, gedung_bawaan)
        except L.GalatValidasi as e:
            st.error(str(e))
            return
        st.success(f"{h['masuk']} laporan berhasil diimpor.")
        if h["dilewati"]:
            st.warning(f"{len(h['dilewati'])} baris dilewati:")
            st.dataframe(pd.DataFrame(h["dilewati"], columns=["Baris", "Alasan"]), hide_index=True)


def _data():
    jumlah = db.jumlah_per_sumber()
    label = {"aplikasi": "Dari aplikasi", "impor": "Hasil impor", "contoh": "Data contoh"}
    a = st.columns(3)
    for kol, (kunci, nama) in zip(a, label.items()):
        kol.metric(nama, jumlah.get(kunci, 0))
    st.caption("Data contoh dibuat otomatis agar demo tidak kosong. Hapus sebelum memakai data nyata.")
    b1, b2 = st.columns(2)
    if b1.button("Hapus data contoh", icon=":material/delete:", disabled=not jumlah.get("contoh")):
        n = db.hapus_sumber("contoh")
        st.session_state["pesan_admin"] = f"{n} data contoh dihapus."
        st.rerun()
    if b2.button("Buat ulang data contoh", icon=":material/restart_alt:", disabled=bool(jumlah.get("contoh"))):
        from .contoh import buat_data_contoh
        buat_data_contoh()
        st.session_state["pesan_admin"] = "Data contoh dibuat ulang."
        st.rerun()


def halaman_admin():
    if not _masuk():
        return
    a, b = st.columns([5, 1])
    a.title("Dasbor admin")
    if b.button("Keluar", icon=":material/logout:"):
        st.session_state.pop("admin")
        st.rerun()
    if pesan := st.session_state.pop("pesan_admin", None):
        st.toast(pesan, icon=":material/check_circle:")
    df = _siapkan_df()
    t1, t2, t3, t4 = st.tabs(["Ringkasan", "Kelola laporan", "Impor & ekspor", "Data"])
    with t1:
        _dasbor(df)
    with t2:
        _kelola(df)
    with t3:
        _impor_ekspor()
    with t4:
        _data()
