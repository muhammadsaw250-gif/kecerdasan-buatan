"""Skenario uji searching (S1-S3) dan reasoning (K1-K5). Jalankan: python uji.py"""
import kb_core as kb

SKENARIO = [
    ("S1", "UMMI", "Langit Selabintana", kb.fakta(waktu="sore", hari="kerja", cuaca="cerah", kendaraan="motor")),
    ("S2", "UMMI", "Pasar Pelita", kb.fakta(waktu="pagi", hari="kerja", cuaca="cerah", kendaraan="mobil",
                                           ruas=1, kondisi_ruas="macet")),
    ("S3", "Pasar Pelita", "Langit Selabintana", kb.fakta(waktu="pagi", hari="kerja", cuaca="cerah", kendaraan="mobil",
                                                         ruas=1, kondisi_ruas="macet")),
    ("S4", "UMMI", "Situ Gunung", kb.fakta(waktu="pagi", hari="libur", cuaca="hujan_lebat", kendaraan="motor")),
]

# (kode, tujuan, fakta masukan, kumpulan aturan yang diharapkan terpicu)
KASUS = [
    ("K1", "Langit Selabintana", kb.fakta(waktu="sore", hari="kerja", cuaca="cerah", kendaraan="motor"), {"R2"}),
    ("K2", "Situ Gunung", kb.fakta(waktu="siang", hari="kerja", cuaca="hujan_lebat", kendaraan="motor"),
     {"R5", "R6", "R7", "R15"}),
    ("K3", "Pasar Pelita", kb.fakta(waktu="siang", hari="kerja", cuaca="cerah", kendaraan="mobil",
                                   ruas=0, kondisi_ruas="ditutup"), {"R8", "R11"}),
    ("K4", "Situ Gunung", kb.fakta(waktu="malam", hari="kerja", cuaca="cerah", kendaraan="motor"), {"R13", "R15"}),
    ("K5", "Alun-alun Sukabumi", kb.fakta(waktu="pagi", hari="libur", cuaca="hujan", kendaraan="motor"),
     {"R3", "R4", "R14"}),
]


def tabel_searching(simpul, sisi):
    baris = []
    for kode, awal, tujuan, f in SKENARIO:
        if awal not in simpul or tujuan not in simpul:
            continue
        for algo, r in kb.jalankan(f, awal, tujuan, simpul, sisi)["hasil"].items():
            baris.append({"Skenario": kode, "Algoritma": algo,
                          "Rute": " > ".join(r["jalur"]) if r["ada"] else "Tidak ada rute",
                          "Path cost (km)": round(r["biaya"], 2) if r["ada"] else None,
                          "Simpul diekspansi": r["ekspansi"], "Waktu (ms)": round(r["ms"], 4)})
    return baris


def tabel_reasoning(simpul, sisi):
    baris = []
    for kode, tujuan, f, harapan in KASUS:
        if tujuan not in simpul:
            continue
        terpicu, sw = kb.inferensi(f, simpul[tujuan]["tag"] == "alam", sisi)
        sistem = {r.kode for r in terpicu}
        baris.append({"Kasus": kode, "Fakta masukan": ", ".join(f"{k}={v}" for k, v in f.items() if v is not None),
                      "Hasil sistem": ", ".join(sorted(sistem, key=lambda x: int(x[1:]))),
                      "Hasil yang diharapkan": ", ".join(sorted(harapan, key=lambda x: int(x[1:]))),
                      "Sesuai": "Ya" if sistem == harapan else "Tidak"})
    return baris


if __name__ == "__main__":
    s, e = kb.muat_graf()
    for judul, tabel in (("PENGUJIAN SEARCHING", tabel_searching(s, e)), ("PENGUJIAN REASONING", tabel_reasoning(s, e))):
        print("\n" + judul)
        for b in tabel:
            print(" | ".join(str(v) for v in b.values()))
