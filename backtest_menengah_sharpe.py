"""EKSPLORASI (setelah hasil keluar): walk-forward yang sama, tetapi kriteria = Sharpe latih tertinggi (seperti uji-uji lain);
rencana sekarang tetap kecuali ada yang lebih tinggi > 0,10."""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import backtest_pasar as BP, backtest_optimal as BO, backtest_menengah as BM, scanner as S
from concurrent.futures import ProcessPoolExecutor
cfg = S.load_config(); T, ph = BP.muat_sinyal(cfg)
U = T[~T["meme"] & T["strategi"].isin(BO.INTI + BM.TAMBAHAN)].copy()
B = U[U["strategi"].isin(BM.INTI)].copy()
NET, HARI = BM.simulasikan(B, cfg); ok = ~np.isnan(NET).any(axis=1); B = B[ok].copy()
BM._NET, BM._HARI = NET[ok], HARI[ok]; B["_pos"] = np.arange(len(B))
def nilai(args):
    Tt, a, b, n = args
    if len(Tt) < 30: return -9.0, -1e9
    ms = [BP.metrik(BP.portofolio(Tt, a, b, 5, s)["kurva"]) for s in range(n)]
    return float(np.median([m["sharpe"] for m in ms if np.isfinite(m["sharpe"])] or [-9])), float(np.median([m["total"] for m in ms]))
akhir = B["ts"].max(); a0 = pd.Timestamp("2023-01-01"); a1 = pd.Timestamp(pd.read_csv(BO.CANDLE, usecols=["tanggal"])["tanggal"].max()) + pd.Timedelta(days=1)
aw = B["ts"].min(); kol = ["tanggal", "symbol", "strategi", "net", "hari", "ts", "keluar"]; bag_d, bag_b, out = [], [], {}
with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
    for th in range(2023, akhir.year + 1):
        m = pd.Timestamp(f"{th}-01-01"); sel = BP.pilih_v2(U[(U["keluar"] < m) & U["strategi"].isin(BO.INTI)], U["ts"].min(), m)
        cap = int(sel["long"]["batas"]); Bl = BP.gerbang(B, "long", cap); L = Bl[Bl["ts"] + pd.Timedelta(days=BM.MAKS) < m]
        pil = {s: 0 for s in BM.INTI}
        for s in BM.INTI:
            sar = list(ex.map(nilai, [(BM.pasang(L, dict(pil, **{s: j})), aw, m, 10) for j in range(len(BM.KELUAR))]))
            top = sorted(set(sorted(range(len(BM.KELUAR)), key=lambda j: -sar[j][0])[:5]) | {0})
            hal = dict(zip(top, ex.map(nilai, [(BM.pasang(L, dict(pil, **{s: j})), aw, m, 25) for j in top])))
            best = max(hal, key=lambda j: hal[j][0]); pil[s] = best if hal[best][0] > hal[0][0] + 0.10 else 0
        out[th] = {s: BM.teks(BM.KELUAR[j]) for s, j in pil.items()}; print(th, out[th], flush=True)
        uji = Bl[(Bl["ts"] >= m) & (Bl["ts"] <= min(pd.Timestamp(f"{th}-12-31"), akhir))]
        bag_d.append(BM.pasang(uji, {s: 0 for s in BM.INTI})); bag_b.append(BM.pasang(uji, pil))
Td, Tb = pd.concat(bag_d), pd.concat(bag_b)
rd, rb = BP.uji_portofolio(Td[kol], a0, a1), BP.uji_portofolio(Tb[kol], a0, a1)
lebih = int((np.array(rb["_total"]) > np.array(rd["_total"])).sum())
for nm, r in (("sekarang", rd), ("sharpe-wf", rb)):
    print(nm, {k: r[k] for k in ("total", "maxdd", "sharpe", "menang", "transaksi", "per_tahun")})
print("total lebih tinggi di", lebih, "/100")
json.dump(dict(per_tahun={str(k): v for k, v in out.items()}, sekarang={k: rd[k] for k in ("total", "maxdd", "sharpe", "menang", "transaksi", "per_tahun")},
               sharpe_wf={k: rb[k] for k in ("total", "maxdd", "sharpe", "menang", "transaksi", "per_tahun")}, lebih_tinggi=lebih),
          open("backtest_menengah/eksplorasi_sharpe.json", "w"), ensure_ascii=False, indent=1)
