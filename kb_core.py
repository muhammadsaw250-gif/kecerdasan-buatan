"""Inti sistem: graf, penalaran (forward chaining), dan pencarian (BFS, UCS, A*)."""
import csv
import heapq
import math
import time
from collections import deque, namedtuple
from pathlib import Path

DATA = Path(__file__).parent / "data"
ALFABET = "23456789CFGHJMPQRVWX"
RESOLUSI = [20, 1, 0.05, 0.0025, 0.000125]


# ---------- Data ----------
def plus_code(kode, awalan="6P58"):
    """Plus Code pendek Google Maps (wilayah Sukabumi) -> (lintang, bujur)."""
    token = kode.strip().split()[0].replace("+", "").upper()
    d = [ALFABET.index(c) for c in awalan + token]
    lat = -90 + sum(d[2 * i] * RESOLUSI[i] for i in range(5))
    lon = -180 + sum(d[2 * i + 1] * RESOLUSI[i] for i in range(5))
    return lat + RESOLUSI[4] / 2, lon + RESOLUSI[4] / 2


def haversine(p, q):
    """Jarak garis lurus (km) antara dua titik (lintang, bujur)."""
    r = math.pi / 180
    dp, dl = (q[0] - p[0]) * r, (q[1] - p[1]) * r
    x = math.sin(dp / 2) ** 2 + math.cos(p[0] * r) * math.cos(q[0] * r) * math.sin(dl / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(x))


def muat_graf(file_titik=None, file_ruas=None):
    """Baca titik.csv dan ruas.csv. Jarak kosong = estimasi Haversine x 1,3 (x 1,5 untuk tanjakan)."""
    simpul, sisi = {}, []
    with open(file_titik or DATA / "titik.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            pos = (float(r["lintang"]), float(r["bujur"])) if r["lintang"].strip() else plus_code(r["plus_code"])
            simpul[r["nama"].strip()] = {"pos": pos, "tag": r["tag"].strip(), "sumber": (r.get("sumber") or "").strip()}
    with open(file_ruas or DATA / "ruas.csv", encoding="utf-8", newline="") as f:
        for i, r in enumerate(csv.DictReader(f)):
            a, b = r["a"].strip(), r["b"].strip()
            tags = [t.strip() for t in r["tag"].split(";") if t.strip()]
            if r["jarak_km"].strip():
                d, sumber = float(r["jarak_km"].replace(",", ".")), r["sumber"].strip() or "Google Maps"
            else:
                faktor = 1.5 if "tanjakan" in tags else 1.3
                d, sumber = round(haversine(simpul[a]["pos"], simpul[b]["pos"]) * faktor, 2), "estimasi"
            sisi.append({"i": i, "a": a, "b": b, "d": d, "tags": tags, "sumber": sumber})
    return simpul, sisi


def ruas_bermasalah(simpul, sisi):
    """Ruas yang jaraknya lebih pendek dari garis lurus (heuristik A* tidak admissible)."""
    return [e for e in sisi if e["d"] < haversine(simpul[e["a"]]["pos"], simpul[e["b"]]["pos"]) - 1e-9]


# ---------- Basis pengetahuan ----------
Aturan = namedtuple("Aturan", "kode jika maka kondisi efek peringatan")


def kali(tag, faktor):
    def efek(e, f, m, t):
        return (m * faktor, t) if tag is None or tag in e["tags"] else (m, t)
    return efek


def tutup(tag):
    def efek(e, f, m, t):
        return (m, True) if tag in e["tags"] else (m, t)
    return efek


def kali_ruas(faktor):
    def efek(e, f, m, t):
        return (m * faktor, t) if e["i"] == f["ruas"] else (m, t)
    return efek


def tutup_ruas(e, f, m, t):
    return (m, True) if e["i"] == f["ruas"] else (m, t)


ATURAN = [
    Aturan("R1", "waktu = pagi dan hari = kerja", "Bobot ruas arteri x 1,3",
           lambda f, alam: f["waktu"] == "pagi" and f["hari"] == "kerja", kali("arteri", 1.3), False),
    Aturan("R2", "waktu = sore dan hari = kerja", "Bobot ruas arteri x 1,5",
           lambda f, alam: f["waktu"] == "sore" and f["hari"] == "kerja", kali("arteri", 1.5), False),
    Aturan("R3", "hari = libur", "Bobot ruas menuju wisata x 1,4",
           lambda f, alam: f["hari"] == "libur", kali("wisata", 1.4), False),
    Aturan("R4", "cuaca = hujan", "Bobot semua ruas x 1,2",
           lambda f, alam: f["cuaca"] == "hujan", kali(None, 1.2), False),
    Aturan("R5", "cuaca = hujan_lebat", "Bobot semua ruas x 1,3",
           lambda f, alam: f["cuaca"] == "hujan_lebat", kali(None, 1.3), False),
    Aturan("R6", "cuaca = hujan_lebat", "Bobot ruas tanjakan x 1,5 tambahan",
           lambda f, alam: f["cuaca"] == "hujan_lebat", kali("tanjakan", 1.5), False),
    Aturan("R7", "cuaca = hujan_lebat dan kendaraan = motor", "Ruas tanjakan ditutup",
           lambda f, alam: f["cuaca"] == "hujan_lebat" and f["kendaraan"] == "motor", tutup("tanjakan"), False),
    Aturan("R8", "kendaraan = mobil", "Bobot ruas sempit x 1,5",
           lambda f, alam: f["kendaraan"] == "mobil", kali("sempit", 1.5), False),
    Aturan("R9", "kondisi ruas = padat", "Bobot ruas dilaporkan x 1,5",
           lambda f, alam: f["ruas"] is not None and f["kondisi_ruas"] == "padat", kali_ruas(1.5), False),
    Aturan("R10", "kondisi ruas = macet", "Bobot ruas dilaporkan x 2",
           lambda f, alam: f["ruas"] is not None and f["kondisi_ruas"] == "macet", kali_ruas(2.0), False),
    Aturan("R11", "kondisi ruas = ditutup", "Ruas dilaporkan dihapus dari graf",
           lambda f, alam: f["ruas"] is not None and f["kondisi_ruas"] == "ditutup", tutup_ruas, False),
    Aturan("R12", "kendaraan = motor dan kondisi ruas = macet", "Bobot ruas dilaporkan x 0,7 (motor bisa menyelip)",
           lambda f, alam: f["ruas"] is not None and f["kendaraan"] == "motor" and f["kondisi_ruas"] == "macet",
           kali_ruas(0.7), False),
    Aturan("R13", "waktu = malam", "Bobot ruas menuju wisata x 1,3 (penerangan kurang)",
           lambda f, alam: f["waktu"] == "malam", kali("wisata", 1.3), False),
    Aturan("R14", "hari = libur dan waktu = pagi", "Bobot ruas pusat kota x 1,4 (keramaian)",
           lambda f, alam: f["hari"] == "libur" and f["waktu"] == "pagi", kali("pusat", 1.4), False),
    Aturan("R15", "tujuan = wisata alam dan (waktu = malam atau cuaca = hujan_lebat)",
           "Peringatan: kunjungan ke wisata alam tidak disarankan",
           lambda f, alam: alam and (f["waktu"] == "malam" or f["cuaca"] == "hujan_lebat"), None, True),
]


def fakta(waktu="siang", hari="kerja", cuaca="cerah", kendaraan="motor", ruas=None, kondisi_ruas="lancar"):
    return {"waktu": waktu, "hari": hari, "cuaca": cuaca, "kendaraan": kendaraan,
            "ruas": ruas, "kondisi_ruas": kondisi_ruas}


def inferensi(f, alam, sisi):
    """Forward chaining: aturan yang terpenuhi mengubah bobot atau menutup ruas."""
    terpicu = [r for r in ATURAN if r.kondisi(f, alam)]
    hasil = []
    for e in sisi:
        m, t = 1.0, False
        for r in terpicu:
            if r.efek:
                m, t = r.efek(e, f, m, t)
        hasil.append({**e, "m": m, "tutup": t, "w": e["d"] * m})
    return terpicu, hasil


# ---------- Searching ----------
def _adj(sisi_w):
    adj = {}
    for e in sisi_w:
        if not e["tutup"]:
            adj.setdefault(e["a"], []).append((e["b"], e["w"]))
            adj.setdefault(e["b"], []).append((e["a"], e["w"]))
    return adj


def _susun(par, n, adj, ex):
    jalur = []
    while n is not None:
        jalur.append(n)
        n = par[n]
    jalur.reverse()
    biaya = sum(next(w for t, w in adj[jalur[k]] if t == jalur[k + 1]) for k in range(len(jalur) - 1))
    return {"ada": True, "jalur": jalur, "biaya": biaya, "ekspansi": ex}


def bfs(adj, s, g):
    par, q, ex = {s: None}, deque([s]), 0
    while q:
        n = q.popleft()
        ex += 1
        if n == g:
            return _susun(par, n, adj, ex)
        for t, _ in adj.get(n, []):
            if t not in par:
                par[t] = n
                q.append(t)
    return {"ada": False, "ekspansi": ex}


def terbaik(adj, s, g, h):
    """UCS bila h(n)=0; A* bila h(n) adalah heuristik. Urutan: f(n) = g(n) + h(n)."""
    gs, par, pq, selesai, ex = {s: 0.0}, {s: None}, [(h(s), s)], set(), 0
    while pq:
        _, n = heapq.heappop(pq)
        if n in selesai:
            continue
        selesai.add(n)
        ex += 1
        if n == g:
            return _susun(par, n, adj, ex)
        for t, w in adj.get(n, []):
            ng = gs[n] + w
            if t not in gs or ng < gs[t]:
                gs[t], par[t] = ng, n
                heapq.heappush(pq, (ng + h(t), t))
    return {"ada": False, "ekspansi": ex}


def jalankan(f, awal, tujuan, simpul, sisi, ulang=300):
    alam = simpul[tujuan]["tag"] == "alam"
    terpicu, sw = inferensi(f, alam, sisi)
    adj = _adj(sw)
    # h(n) = Haversine x min(1, pengali terkecil) agar tetap admissible setelah reasoning
    hk = min([1.0] + [e["m"] for e in sw if not e["tutup"]])
    h = lambda n: haversine(simpul[n]["pos"], simpul[tujuan]["pos"]) * hk
    algo = {"BFS": lambda: bfs(adj, awal, tujuan),
            "UCS": lambda: terbaik(adj, awal, tujuan, lambda n: 0.0),
            "A*": lambda: terbaik(adj, awal, tujuan, h)}
    hasil = {}
    for nama, fn in algo.items():
        t0 = time.perf_counter()
        for _ in range(ulang):
            r = fn()
        r["ms"] = (time.perf_counter() - t0) / ulang * 1000
        hasil[nama] = r
    return {"terpicu": terpicu, "sisi": sw, "hasil": hasil, "hk": hk}
