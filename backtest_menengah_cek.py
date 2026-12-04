"""EKSPLORASI (setelah hasil uji menengah keluar): beberapa cara keluar dibandingkan di 2020–22 dan 2023–26 secara terpisah."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, json
import backtest_pasar as BP, backtest_optimal as BO, backtest_menengah as BM, scanner as S
cfg = S.load_config(); T, ph = BP.muat_sinyal(cfg)
U = T[~T["meme"] & T["strategi"].isin(BO.INTI + BM.TAMBAHAN)].copy()
B = U[U["strategi"].isin(BM.INTI)].copy()
NET, HARI = BM.simulasikan(B, cfg); ok = ~np.isnan(NET).any(axis=1); B = B[ok].copy()
BM._NET, BM._HARI = NET[ok], HARI[ok]; B["_pos"] = np.arange(len(B))
H = json.load(open("backtest_menengah/hasil.json"))
cap = {int(t): w["batas"] for t, w in H["walk"].items()}
def gate(d):   # batas tiap tahun uji; sebelum 2023 pakai batas 2023 (= tanpa batas: 6)
    return pd.concat([BP.gerbang(d[d["ts"].dt.year == y], "long", cap.get(y, cap[2023])) for y in sorted(d["ts"].dt.year.unique())])
G = gate(B)
cari = lambda **kw: next(j for j, k in enumerate(BM.KELUAR) if all(k.get(a) == b for a, b in kw.items()))
P = {"Sekarang (TP1 5%, 30 hari)": 0,
     "TP1 +20% jual semua · SL 12% · 60 hari": cari(jenis="rencana", tp1=20, sl=12, porsi=1.0, maks=60),
     "TP1 +15% jual semua · SL 12% · 60 hari": cari(jenis="rencana", tp1=15, sl=12, porsi=1.0, maks=60),
     "TP1 +30% jual semua · SL 12% · 90 hari": cari(jenis="rencana", tp1=30, sl=12, porsi=1.0, maks=90),
     "TP1 +10% 50%, sisa +20% · SL 12% · 60 hari": cari(jenis="rencana", tp1=10, sl=12, porsi=0.5, maks=60),
     "Trailing 30% · SL 12%": cari(jenis="trailing", jarak=30, sl=12),
     "Ikuti tren MA50 · SL 12%": cari(jenis="tren", ma=50, sl=12, konf=1)}
kol = ["tanggal", "symbol", "strategi", "net", "hari", "ts", "keluar"]
akhir = pd.Timestamp(pd.read_csv(BO.CANDLE, usecols=["tanggal"])["tanggal"].max()) + pd.Timedelta(days=1)
for nm, j in P.items():
    X = BM.pasang(G, {s: j for s in BM.INTI})[kol]
    a = BP.uji_portofolio(X[X["ts"] < "2022-07-01"], X["ts"].min(), pd.Timestamp("2023-01-01"))
    b = BP.uji_portofolio(X[X["ts"] >= "2023-01-01"], pd.Timestamp("2023-01-01"), akhir)
    print(f"{nm:44s} | 2020–22: {a['total']:+7.1f}% dd {a['maxdd']:6.1f} sh {a['sharpe']:5.2f} menang {a['menang']}% | "
          f"2023–26: {b['total']:+7.1f}% dd {b['maxdd']:6.1f} sh {b['sharpe']:5.2f} menang {b['menang']}% | per tahun {b['per_tahun']}")
