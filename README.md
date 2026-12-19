# Rute Sukabumi: Searching dan Reasoning

Project akhir Kecerdasan Buatan. Rute dari Kampus UMMI ke destinasi di Sukabumi dengan BFS, UCS, A*, dan forward chaining (15 aturan).

## Menjalankan
    python -m venv .venv
    .venv\Scripts\activate        (Windows) / source .venv/bin/activate (Linux, macOS)
    pip install -r requirements.txt
    streamlit run app.py
    python uji.py                 (hasil uji tanpa antarmuka)

## Data
- `data/titik.csv`: nama, Plus Code Google Maps (atau isi lintang dan bujur), tag (`alam` untuk wisata alam), sumber data.
- `data/ruas.csv`: dua titik yang terhubung, `jarak_km` dari Google Maps (kosong = estimasi), tag dipisah titik koma: arteri, pusat, wisata, tanjakan, sempit.
