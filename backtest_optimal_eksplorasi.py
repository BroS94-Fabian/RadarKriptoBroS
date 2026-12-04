"""backtest_optimal_eksplorasi.py — EKSPLORASI (dirancang SETELAH hasil uji utama keluar): kriteria 'total untung latih tertinggi, asal Sharpe latih tidak
lebih buruk dari rencana sekarang − 0,10'. Tidak ikut putusan; untuk dilaporkan apa adanya."""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import backtest_pasar as BP, backtest_optimal as BO, scanner as S
from concurrent.futures import ProcessPoolExecutor
cfg = S.load_config(); T, ph = BP.muat_sinyal(cfg)
U = T[~T["meme"] & T["strategi"].isin(BO.INTI)].copy()
NET, HARI = BO.simulasikan(U, cfg); ok = ~np.isnan(NET).any(axis=1)
U = U[ok].copy(); BO._NET, BO._HARI = NET[ok], HARI[ok]; U["_pos"] = np.arange(len(U))
U["net"], U["hari"] = BO._NET[:, BO.BAWAAN], BO._HARI[:, BO.BAWAAN]; U["keluar"] = U["ts"] + pd.to_timedelta(U["hari"].clip(lower=1), unit="D")
def nilai(args):
    Tt, a, b = args
    ms = [BP.metrik(BP.portofolio(Tt, a, b, 5, s)["kurva"]) for s in range(25)]
    return float(np.median([m["sharpe"] for m in ms if np.isfinite(m["sharpe"])] or [-9])), float(np.median([m["total"] for m in ms]))
akhir = U["ts"].max(); a0, a1 = pd.Timestamp("2023-01-01"), akhir + pd.Timedelta(days=31); aw = U["ts"].min()
SISI = BO.SISI; bag_d, bag_b, pil_th = [], [], {}
with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
    def pilih(L, a, b):
        pil = {s: BO.BAWAAN for s in BO.INTI}
        for s in BO.INTI:
            if (L["strategi"] == s).sum() < 30: continue
            res = list(ex.map(nilai, [(BO.pasang(L, dict(pil, **{s: k})), a, b) for k in range(len(BO.GRID))]))
            sb = res[BO.BAWAAN][0]
            cand = [k for k in range(len(BO.GRID)) if res[k][0] >= sb - 0.10]
            pil[s] = max(cand, key=lambda k: res[k][1])
        return pil
    for th in range(2023, akhir.year + 1):
        m = pd.Timestamp(f"{th}-01-01"); sel = BP.pilih_v2(U[U["keluar"] < m], aw, m); bt = {s: int(sel[s]["batas"]) for s in ("long", "short")}
        gate = lambda d: pd.concat([BP.gerbang(d[d["strategi"].map(SISI) == s], s, bt[s]) for s in ("long", "short")])
        pil = pilih(gate(U[U["keluar"] < m]), aw, m); pil_th[th] = {s: BO.teks_rencana(BO.GRID[k]) for s, k in pil.items()}
        uji = gate(U[(U["ts"] >= m) & (U["ts"] <= min(pd.Timestamp(f"{th}-12-31"), akhir))])
        bag_d.append(BO.pasang(uji, {s: BO.BAWAAN for s in BO.INTI})); bag_b.append(BO.pasang(uji, pil))
        print(th, pil_th[th], flush=True)
    sel = BP.pilih_v2(U, aw, a1); bt = {s: int(sel[s]["batas"]) for s in ("long", "short")}
    fin = pilih(pd.concat([BP.gerbang(U[U["strategi"].map(SISI) == s], s, bt[s]) for s in ("long", "short")]), aw, a1)
kol = ["tanggal", "symbol", "strategi", "net", "hari", "ts", "keluar"]
Td, Tb = pd.concat(bag_d), pd.concat(bag_b)
out = {}
for mk in (5, 3):
    rd, rb = BP.uji_portofolio(Td[kol], a0, a1, mk), BP.uji_portofolio(Tb[kol], a0, a1, mk)
    lebih = int((np.array(rb["_total"]) > np.array(rd["_total"])).sum())
    out[mk] = dict(sekarang={k: rd[k] for k in ("total", "maxdd", "sharpe", "menang", "transaksi", "per_tahun")},
                   eksplorasi={k: rb[k] for k in ("total", "maxdd", "sharpe", "menang", "transaksi", "per_tahun")}, lebih_tinggi=lebih)
    print(mk, "slot | sekarang:", out[mk]["sekarang"], "\n        eksplorasi:", out[mk]["eksplorasi"], "| total lebih tinggi di", lebih, "/100")
for s in BO.INTI:
    a, b = Td[Td.strategi == s], Tb[Tb.strategi == s]
    print(s, "sekarang", BP.ringkas(a), "| eksplorasi", BP.ringkas(b))
print("model akhir:", {s: BO.teks_rencana(BO.GRID[k]) for s, k in fin.items()})
json.dump(dict(per_tahun={str(k): v for k, v in pil_th.items()}, hasil={str(k): v for k, v in out.items()},
               akhir={s: dict(BO.GRID[k], idx=k, teks=BO.teks_rencana(BO.GRID[k])) for s, k in fin.items()},
               per_strategi={s: dict(sekarang=BP.ringkas(Td[Td.strategi == s]), eksplorasi=BP.ringkas(Tb[Tb.strategi == s])) for s in BO.INTI}),
          open("backtest_optimal/eksplorasi.json", "w"), ensure_ascii=False, indent=1, default=str)
