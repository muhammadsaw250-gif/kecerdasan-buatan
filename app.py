"""Aplikasi Streamlit: Rute Sukabumi (searching + reasoning). Jalankan: streamlit run app.py"""
import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

import kb_core as kb
import uji

st.set_page_config(page_title="Rute Sukabumi", layout="wide")
st.markdown("""<style>
.block-container{padding-top:1.6rem;max-width:1300px}
[data-testid="stMetric"]{background:#fff;border:1px solid #cfdbe0;border-radius:8px;padding:10px 14px}
</style>""", unsafe_allow_html=True)


def csv_unduh(df, nama_file, label="Unduh CSV"):
    st.download_button(label, df.to_csv(index=False).encode("utf-8"), nama_file, "text/csv")


simpul, sisi = kb.muat_graf()
nama = list(simpul)
n_gmaps = sum(e["sumber"] != "estimasi" for e in sisi)

st.title("Rute Sukabumi: Searching dan Reasoning")
st.caption("Rute dari Kampus UMMI ke destinasi wisata di Sukabumi. Aturan (forward chaining) menyesuaikan bobot ruas "
           "dengan kondisi, lalu BFS, UCS, dan A* mencari rute.")
st.caption(f"Data: {len(simpul)} titik dan {len(sisi)} ruas. Jarak dari Google Maps: {n_gmaps} dari {len(sisi)} ruas"
           + ("; sisanya estimasi (lihat tab Data)." if n_gmaps < len(sisi) else "."))
for e in kb.ruas_bermasalah(simpul, sisi):
    st.error(f"Jarak {e['a']} - {e['b']} lebih pendek dari garis lurus; periksa data/ruas.csv.")

with st.sidebar:
    st.header("Fakta masukan")
    awal = st.selectbox("Titik awal", nama, index=0)
    tujuan = st.selectbox("Tujuan", nama, index=len(nama) - 1)
    waktu = st.selectbox("Waktu", ["pagi", "siang", "sore", "malam"], index=2)
    hari = st.selectbox("Hari", ["kerja", "libur"])
    cuaca = st.selectbox("Cuaca", ["cerah", "hujan", "hujan_lebat"])
    kendaraan = st.selectbox("Kendaraan", ["motor", "mobil"])
    ruas = st.selectbox("Ruas yang dilaporkan", [None] + [e["i"] for e in sisi],
                        format_func=lambda i: "(tidak ada)" if i is None else f"{sisi[i]['a']} - {sisi[i]['b']}")
    kondisi = st.selectbox("Kondisi ruas tersebut", ["lancar", "padat", "macet", "ditutup"])
    st.divider()
    tampil = st.radio("Algoritma pada peta", ["BFS", "UCS", "A*"], index=2, horizontal=True)

f = kb.fakta(waktu, hari, cuaca, kendaraan, ruas, kondisi)
if awal == tujuan:
    st.info("Titik awal dan tujuan sama. Pilih tujuan yang berbeda.")
    st.stop()
res = kb.jalankan(f, awal, tujuan, simpul, sisi)
for r in res["terpicu"]:
    if r.peringatan:
        st.warning(f"{r.kode}: {r.maka}")
bobot = {}
for e in res["sisi"]:
    bobot[(e["a"], e["b"])] = bobot[(e["b"], e["a"])] = e["w"]

t_rute, t_bandingkan, t_aturan, t_data, t_uji, t_tentang = st.tabs(
    ["Rute", "Perbandingan", "Reasoning", "Data", "Pengujian", "Tentang"])

with t_rute:
    r = res["hasil"][tampil]
    if r["ada"]:
        c = st.columns(4)
        c[0].metric("Path cost", f"{r['biaya']:.2f} km")
        c[1].metric("Ruas dilalui", len(r["jalur"]) - 1)
        c[2].metric("Simpul diekspansi", r["ekspansi"])
        c[3].metric("Waktu eksekusi", f"{r['ms']:.4f} ms")
    else:
        st.error("Tidak ada rute: ruas yang dibutuhkan ditutup oleh aturan.")
    kiri, kanan = st.columns([3, 2])
    with kiri:
        lintang = [v["pos"][0] for v in simpul.values()]
        bujur = [v["pos"][1] for v in simpul.values()]
        peta = folium.Map(location=[sum(lintang) / len(lintang), sum(bujur) / len(bujur)], zoom_start=12, tiles="OpenStreetMap")
        peta.fit_bounds([[min(lintang), min(bujur)], [max(lintang), max(bujur)]], padding=(30, 30))
        jalur = set(zip(r["jalur"], r["jalur"][1:])) | set(zip(r["jalur"][1:], r["jalur"])) if r["ada"] else set()
        for e in res["sisi"]:
            p, q = simpul[e["a"]]["pos"], simpul[e["b"]]["pos"]
            aktif = (e["a"], e["b"]) in jalur
            folium.PolyLine([p, q], color="#c2185b" if aktif else ("#888888" if e["tutup"] else "#3a7ca5"),
                            weight=6 if aktif else 3, opacity=0.9 if aktif else 0.6, dash_array="8" if e["tutup"] else None,
                            tooltip=f"{e['a']} - {e['b']}: " + ("ditutup" if e["tutup"] else f"{e['w']:.2f} km")).add_to(peta)
        for k, v in simpul.items():
            warna = "green" if k == awal else "red" if k == tujuan else "blue"
            folium.Marker(v["pos"], tooltip=k, popup=f"{k}<br>{v['pos'][0]:.6f}, {v['pos'][1]:.6f}",
                          icon=folium.Icon(color=warna)).add_to(peta)
        st_folium(peta, height=520, use_container_width=True, returned_objects=[])
        st.caption("Garis lurus antartitik mewakili ruas; bentuk jalan sebenarnya tidak digambar. "
                   "Merah muda = rute terpilih, abu-abu putus-putus = ruas ditutup aturan.")
    with kanan:
        st.subheader(f"Langkah rute ({tampil})")
        if r["ada"]:
            for k in range(len(r["jalur"]) - 1):
                a, b = r["jalur"][k], r["jalur"][k + 1]
                st.markdown(f"{k + 1}. **{a}** ke **{b}** ({bobot[(a, b)]:.2f} km)")
            st.markdown(f"Total: **{r['biaya']:.2f} km** (bobot setelah reasoning)")
        else:
            st.write("-")

with t_bandingkan:
    baris = [{"Algoritma": a, "Rute": " > ".join(x["jalur"]) if x["ada"] else "Tidak ada rute",
              "Path cost (km)": round(x["biaya"], 2) if x["ada"] else None,
              "Simpul diekspansi": x["ekspansi"], "Waktu (ms)": round(x["ms"], 4)} for a, x in res["hasil"].items()]
    df = pd.DataFrame(baris)
    st.dataframe(df, hide_index=True, width="stretch")
    k1, k2 = st.columns(2)
    k1.caption("Simpul diekspansi")
    k1.bar_chart(df.set_index("Algoritma")["Simpul diekspansi"])
    k2.caption("Path cost (km)")
    k2.bar_chart(df.set_index("Algoritma")["Path cost (km)"])
    st.caption(f"Waktu = rata-rata 300 kali eksekusi. Faktor heuristik A*: {res['hk']:.2f}. "
               "BFS meminimalkan jumlah ruas, bukan bobot.")
    csv_unduh(df, "perbandingan_algoritma.csv")

with t_aturan:
    st.subheader("Aturan yang terpicu")
    if res["terpicu"]:
        for a in res["terpicu"]:
            st.markdown(f"**{a.kode}**: JIKA {a.jika}, MAKA {a.maka}.")
    else:
        st.write("Tidak ada aturan terpicu; bobot setiap ruas sama dengan jarak dasarnya.")
    st.subheader("Dampak pada ruas")
    st.dataframe(pd.DataFrame([{"Ruas": f"{e['a']} - {e['b']}", "Jarak dasar (km)": e["d"], "Pengali": round(e["m"], 2),
                                "Bobot akhir (km)": None if e["tutup"] else round(e["w"], 2),
                                "Status": "Ditutup" if e["tutup"] else "Aktif"} for e in res["sisi"]]),
                 hide_index=True, width="stretch")
    with st.expander(f"Seluruh basis pengetahuan ({len(kb.ATURAN)} aturan)"):
        kode = {x.kode for x in res["terpicu"]}
        st.dataframe(pd.DataFrame([{"Kode": a.kode, "JIKA": a.jika, "MAKA": a.maka,
                                    "Terpicu": "Ya" if a.kode in kode else "-"} for a in kb.ATURAN]),
                     hide_index=True, width="stretch")

with t_data:
    m = st.columns(3)
    m[0].metric("Titik", len(simpul))
    m[1].metric("Ruas", len(sisi))
    m[2].metric("Jarak dari Google Maps", f"{n_gmaps} / {len(sisi)}")
    st.subheader("Titik")
    dt = pd.DataFrame([{"Nama": k, "Lintang": round(v["pos"][0], 6), "Bujur": round(v["pos"][1], 6),
                        "Tag": v["tag"], "Sumber": v["sumber"]} for k, v in simpul.items()])
    st.dataframe(dt, hide_index=True, width="stretch")
    st.subheader("Ruas")
    de = pd.DataFrame([{"Dari": e["a"], "Ke": e["b"], "Jarak (km)": e["d"], "Sumber jarak": e["sumber"],
                        "Tag": ";".join(e["tags"])} for e in sisi])
    st.dataframe(de, hide_index=True, width="stretch")
    c1, c2 = st.columns(2)
    with c1:
        csv_unduh(dt, "tabel_simpul.csv", "Unduh tabel simpul")
    with c2:
        csv_unduh(de, "tabel_ruas.csv", "Unduh tabel ruas")
    st.caption("Ubah data di folder data/ (titik.csv dan ruas.csv), lalu muat ulang halaman.")

with t_uji:
    st.subheader("Searching (S1 sampai S4)")
    ds = pd.DataFrame(uji.tabel_searching(simpul, sisi))
    st.dataframe(ds, hide_index=True, width="stretch")
    csv_unduh(ds, "hasil_searching.csv")
    st.subheader("Reasoning (K1 sampai K5)")
    dr = pd.DataFrame(uji.tabel_reasoning(simpul, sisi))
    st.dataframe(dr, hide_index=True, width="stretch")
    csv_unduh(dr, "hasil_reasoning.csv")

with t_tentang:
    st.markdown("""
**Alur sistem.** Masukan pengguna (waktu, hari, cuaca, kendaraan, kondisi ruas) diproses mesin inferensi
*forward chaining*. Aturan yang terpenuhi mengalikan bobot ruas atau menutup ruas, lalu BFS, UCS, dan A*
mencari rute pada graf hasilnya.

**Algoritma.** BFS meminimalkan jumlah ruas. UCS memperluas simpul dengan biaya lintasan g(n) terkecil.
A* memakai f(n) = g(n) + h(n), dengan h(n) berupa jarak garis lurus Haversine ke tujuan.
Agar h(n) tetap *admissible* setelah bobot berubah, h(n) dikalikan min(1, pengali terkecil di graf).

**Data.** Koordinat titik berasal dari Plus Code Google Maps dan Wikipedia (kolom Sumber di tab Data).
Jarak ruas yang kolomnya kosong adalah estimasi: Haversine x 1,3 (x 1,5 untuk tanjakan).

**Keterbatasan.** Peta menggambar ruas sebagai garis lurus. Pengali pada aturan adalah asumsi perancang
dan perlu divalidasi dengan sumber atau pengamatan lapangan.
""")
