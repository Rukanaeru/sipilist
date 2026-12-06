"""SIPILIST — aplikasi pelaporan kerusakan fasilitas gedung (Python + Streamlit).

Jalankan:  streamlit run app.py
"""

import streamlit as st

from sipilist import config as K
from sipilist import db
from sipilist.admin import halaman_admin
from sipilist.ui import halaman_beranda, halaman_lacak, halaman_lapor, halaman_tentang

st.set_page_config(page_title="SIPILIST", page_icon=":material/home_repair_service:", layout="wide")


@st.cache_resource
def _siapkan_database():
    db.siapkan()
    return True


_siapkan_database()

halaman = {
    "beranda": st.Page(halaman_beranda, title="Beranda", icon=":material/home:", default=True),
    "lapor": st.Page(halaman_lapor, title="Buat laporan", icon=":material/add_a_photo:", url_path="lapor"),
    "lacak": st.Page(halaman_lacak, title="Lacak laporan", icon=":material/search:", url_path="lacak"),
    "admin": st.Page(halaman_admin, title="Admin", icon=":material/admin_panel_settings:", url_path="admin"),
    "tentang": st.Page(halaman_tentang, title="Tentang", icon=":material/info:", url_path="tentang"),
}
st.session_state["_halaman"] = halaman

with st.sidebar:
    st.markdown(f"### :material/home_repair_service: {K.NAMA_APLIKASI}")
    st.caption(K.KEPANJANGAN)

nav = st.navigation({"Pelapor": [halaman["beranda"], halaman["lapor"], halaman["lacak"]],
                     "Pengelola": [halaman["admin"]], "Info": [halaman["tentang"]]})

with st.sidebar:
    st.divider()
    st.caption(f"{K.KELOMPOK} · Tugas Akhir {K.MATA_KULIAH}  \n{K.INSTANSI}")

nav.run()
