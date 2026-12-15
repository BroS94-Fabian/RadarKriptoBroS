# -*- coding: utf-8 -*-
"""
UJI SINYAL SAHAM AS (S&P 500) — ATURAN DITETAPKAN SEBELUM UJI DIJALANKAN
========================================================================
Pertanyaan: apakah sinyal siklus 4 stage (yang dipakai radar kripto) layak dikirim untuk saham S&P 500?

Data   : candle harian (disesuaikan split & dividen) semua saham S&P 500 SAAT INI + SPY, 2014-01 s/d sekarang.
         Catatan: memakai daftar saham saat ini → bias "penyintas" (saham yang keluar dari indeks tidak ikut),
         sehingga hasil cenderung terlalu bagus.
Sinyal : event beli dari siklus.event_beli (sama persis dengan kripto): awal_stage2, tembus_dasar, pullback_fib.
         Masuk di harga BUKA hari bursa berikutnya (radar jalan setelah bursa tutup). Saham + event yang sama
         tidak dihitung lagi selama 10 hari bursa.
Filter : pasar SPY (strategi.rezim_series: MA50 & kemiringannya) → "semua", "SPY naik", "SPY tidak turun".
Rencana: TP1 ∈ {5, 8, 10}% (jual 50%), TP2 = 2×TP1, SL ∈ {6, 8, 12}%, SL pindah ke harga masuk setelah TP1,
         maks {30, 60} hari bursa (strategi.simulasi; SL & TP di hari yang sama → SL dulu). 18 rencana.
Biaya  : 0,2% per sisi (komisi + selisih kurs aplikasi), tanpa pajak.
Gabungan: 5 susunan event × 3 filter × 18 rencana = 270 kombinasi.
Pilih  : walk-forward per tahun uji 2019…2026. Data latih = semua transaksi yang SUDAH SELESAI sebelum tahun uji.
         Kombinasi terpilih = t-stat (dikelompokkan per bulan) rata-rata bersih per transaksi tertinggi, syarat
         ≥ 60 transaksi latih dan rata-rata > 0. Tidak ada yang memenuhi → tahun itu tanpa transaksi.
Portofolio: maks 10 posisi, modal dibagi rata (backtest_pasar.portofolio), median 25 urutan acak berpasangan.
Pembanding: beli & tahan SPY di periode yang sama.
PUTUSAN (dipasang ke Telegram HANYA bila ketiganya terpenuhi di luar sampel 2019–sekarang):
   1) Sharpe portofolio ≥ Sharpe SPY
   2) rata-rata bersih per transaksi > 0 dengan t-stat (per bulan) ≥ 2
   3) penurunan terdalam portofolio tidak lebih dalam dari SPY
Tidak lolos → radar saham hanya menampilkan stage & kandidat di halaman (pantauan), tanpa sinyal Telegram.
Model live = kombinasi terpilih dengan data latih sampai sekarang (dipakai hanya bila lolos).
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import siklus as SK                     # noqa: E402
import strategi as ST                   # noqa: E402

OUT = os.path.join(ROOT, "saham_data", "backtest")
CANDLE = os.path.join(ROOT, "saham_data", "candle.csv.gz")
EVENT = ("awal_stage2", "tembus_dasar", "pullback_fib")
SUSUNAN = {"awal_stage2": ("awal_stage2",), "tembus_dasar": ("tembus_dasar",), "pullback_fib": ("pullback_fib",),
           "stage2+tembus": ("awal_stage2", "tembus_dasar"), "semua_event": EVENT}
FILTER = {"semua": lambda r: np.ones(len(r), bool), "SPY naik": lambda r: r == "naik", "SPY tidak turun": lambda r: r != "turun"}
RENCANA = [dict(tp1=a, sl=b, maks=m) for a, b, m in itertools.product((5, 8, 10), (6, 8, 12), (30, 60))]
BIAYA = 0.2
JEDA = 10
MAKS_POSISI = 10
BENIH = 25
MIN_LATIH = 60
TAHUN_UJI = list(range(2019, 2027))
MULAI_DATA = "2014-01-01"


def bersih(g: np.ndarray) -> np.ndarray:
    return g - BIAYA - BIAYA * (1 + g / 100)


# --------------------------------------------------------------------------- #
# Tahap data
# --------------------------------------------------------------------------- #
def tahap_data() -> int:
    from saham import data as SD
    daftar = SD.daftar_sp500()
    tk = daftar["ticker"].tolist() + ["SPY"]
    t0 = time.time()
    H = SD.harga(tk, mulai=MULAI_DATA)
    rows = []
    for t, d in H.items():
        d = d.copy()
        d.insert(0, "ticker", t)
        rows.append(d)
    df = pd.concat(rows, ignore_index=True)
    df["time"] = pd.to_datetime(df["time"]).dt.strftime("%Y-%m-%d")
    for k in ("open", "high", "low", "close"):
        df[k] = df[k].astype(float).round(4)
    df["volume"] = df["volume"].fillna(0).astype(np.int64)
    os.makedirs(os.path.dirname(CANDLE), exist_ok=True)
    df.to_csv(CANDLE, index=False, compression="gzip")
    meta = dict(dibuat=datetime.now(timezone.utc).isoformat(timespec="seconds"), saham=len(H), baris=len(df),
                dari=df["time"].min(), sampai=df["time"].max(), tidak_ada=[t for t in tk if t not in H],
                durasi_detik=round(time.time() - t0))
    with open(os.path.join(os.path.dirname(CANDLE), "candle_meta.json"), "w") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    print(meta)
    return 0


# --------------------------------------------------------------------------- #
# Event & simulasi
# --------------------------------------------------------------------------- #
def kerja(job):
    tk, d, rez = job
    o, h, l, c, v = (d[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
    tgl = d["time"].to_numpy()
    if len(c) < 300:
        return []
    F = SK.hitung(o, h, l, c, v)
    out, akhir = [], {}
    for j in range(260, len(c) - 1):
        ev = SK.event_beli(o, h, l, c, F, j)
        if not ev:
            continue
        for nm in ev:
            if j - akhir.get(nm, -999) < JEDA:
                continue
            akhir[nm] = j
            e = o[j + 1]
            if not (e > 0):
                continue
            hi, lo, cl = h[j + 1:], l[j + 1:], c[j + 1:]
            res = []
            for R in RENCANA:
                n = R["maks"]
                plan = dict(entry=e, arah="naik", tp1=e * (1 + R["tp1"] / 100), tp2=e * (1 + 2 * R["tp1"] / 100),
                            sl=e * (1 - R["sl"] / 100), porsi_tp1=0.5)
                s = ST.simulasi(plan, hi[:n], lo[:n], cl[:n], selesai=True)
                k = min(j + s["hari"], len(c) - 1)
                res.append((s["pnl"], tgl[k], len(cl) >= n or s["hasil"] != "batas waktu"))
            out.append(dict(ticker=tk, event=nm, tanggal=tgl[j], ts=tgl[j + 1], rezim=rez.get(tgl[j], "netral"),
                            g=[r[0] for r in res], keluar=[r[1] for r in res], tuntas=[r[2] for r in res]))
    return out


def muat() -> tuple[pd.DataFrame, pd.Series]:
    df = pd.read_csv(CANDLE)
    spy = df[df["ticker"] == "SPY"].sort_values("time")
    rz = ST.rezim_series(spy["close"].to_numpy(float))
    rez = dict(zip(spy["time"], rz))
    spy_c = pd.Series(spy["close"].to_numpy(float), index=pd.to_datetime(spy["time"]))
    jobs = [(t, g.sort_values("time").reset_index(drop=True), rez) for t, g in df.groupby("ticker") if t != "SPY"]
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
        hasil = [x for part in ex.map(kerja, jobs, chunksize=8) for x in part]
    print(f"event: {len(hasil)} dari {len(jobs)} saham ({time.time() - t0:.0f} dtk)")
    E = pd.DataFrame(hasil)
    E["tanggal"] = pd.to_datetime(E["tanggal"])
    E["ts"] = pd.to_datetime(E["ts"])
    return E, spy_c


def transaksi(E: pd.DataFrame, sus: str, fil: str, ri: int) -> pd.DataFrame:
    d = E[E["event"].isin(SUSUNAN[sus])]
    d = d[FILTER[fil](d["rezim"].to_numpy())]
    if not len(d):
        return pd.DataFrame(columns=["ts", "keluar", "net", "symbol", "tanggal", "bulan"])
    g = np.array([x[ri] for x in d["g"]])
    T = pd.DataFrame(dict(ts=d["ts"].to_numpy(), keluar=pd.to_datetime([x[ri] for x in d["keluar"]]),
                          net=bersih(g), symbol=d["ticker"].to_numpy(), tanggal=d["tanggal"].to_numpy(),
                          event=d["event"].to_numpy(), tuntas=[x[ri] for x in d["tuntas"]]))
    # satu saham satu posisi per hari sinyal (event ganda di hari yang sama dihitung sekali)
    T = T.drop_duplicates(["symbol", "ts"]).reset_index(drop=True)
    T["bulan"] = T["ts"].dt.to_period("M").astype(str)
    return T


def t_kluster(T: pd.DataFrame) -> float | None:
    if len(T) < 2:
        return None
    m = T.groupby("bulan")["net"].mean()
    if len(m) < 6 or m.std(ddof=1) == 0:
        return None
    return float(m.mean() / (m.std(ddof=1) / np.sqrt(len(m))))


def pilih(E: pd.DataFrame, batas: pd.Timestamp, cache: dict) -> dict | None:
    best = None
    for sus, fil, ri in itertools.product(SUSUNAN, FILTER, range(len(RENCANA))):
        key = (sus, fil, ri)
        if key not in cache:
            cache[key] = transaksi(E, sus, fil, ri)
        T = cache[key]
        L = T[(T["keluar"] < batas) & T["tuntas"]]
        if len(L) < MIN_LATIH or L["net"].mean() <= 0:
            continue
        t = t_kluster(L)
        if t is None:
            continue
        if best is None or t > best["t"]:
            best = dict(susunan=sus, filter=fil, rencana=ri, t=round(t, 2), n=len(L), rata=round(float(L["net"].mean()), 2),
                        menang=round(float((L["net"] > 0).mean() * 100), 1))
    return best


def teks_rencana(ri: int) -> str:
    R = RENCANA[ri]
    return f"TP1 +{R['tp1']}% (jual 50%) · TP2 +{2 * R['tp1']}% · SL −{R['sl']}% · maks {R['maks']} hari bursa"


def metrik(kurva: pd.Series) -> dict:
    tot = float(kurva.iloc[-1] / kurva.iloc[0] - 1) * 100
    th = (kurva.index[-1] - kurva.index[0]).days / 365.25
    cagr = ((kurva.iloc[-1] / kurva.iloc[0]) ** (1 / th) - 1) * 100 if th > 0 and kurva.iloc[-1] > 0 else float("nan")
    dd = float((kurva / kurva.cummax() - 1).min()) * 100
    bl = kurva.resample("ME").last().pct_change().dropna()
    sh = float(bl.mean() / bl.std() * np.sqrt(12)) if len(bl) > 2 and bl.std() > 0 else float("nan")
    per_th = {str(y): round(float(g.iloc[-1] / g.iloc[0] - 1) * 100, 1) for y, g in kurva.groupby(kurva.index.year)}
    return dict(total=round(tot, 1), cagr=round(cagr, 1), maxdd=round(dd, 1), sharpe=round(sh, 2), per_tahun=per_th)


def uji_port(T: pd.DataFrame, awal, akhir) -> tuple[dict, pd.Series]:
    import backtest_pasar as BP
    runs = [BP.portofolio(T, awal, akhir, MAKS_POSISI, b) for b in range(BENIH)]
    ms = [metrik(r["kurva"]) for r in runs]
    i = int(np.argsort([m["total"] for m in ms])[len(ms) // 2])
    m = ms[i]
    m.update(transaksi=int(np.median([r["transaksi"] for r in runs])),
             menang=round(float(np.nanmedian([r["menang"] or np.nan for r in runs])), 1),
             rata=round(float(np.nanmedian([r["rata"] if r["rata"] is not None else np.nan for r in runs])), 2),
             terisi=round(float(np.median([r["terisi"] for r in runs])), 1),
             total_min=round(min(x["total"] for x in ms), 1), total_maks=round(max(x["total"] for x in ms), 1))
    return m, runs[i]["kurva"]


def tahap_uji() -> int:
    t0 = time.time()
    E, spy = muat()
    cache: dict = {}
    akhir_data = spy.index[-1]
    per_tahun, potong = {}, []
    for th in TAHUN_UJI:
        a = pd.Timestamp(f"{th}-01-01")
        b = min(pd.Timestamp(f"{th}-12-31"), akhir_data)
        sel = pilih(E, a, cache)
        per_tahun[str(th)] = sel
        if sel:
            T = cache[(sel["susunan"], sel["filter"], sel["rencana"])]
            potong.append(T[(T["ts"] >= a) & (T["ts"] <= b)])
        print(th, sel)
    awal = pd.Timestamp(f"{TAHUN_UJI[0]}-01-01")
    U = pd.concat(potong, ignore_index=True) if potong else pd.DataFrame(columns=["ts", "keluar", "net", "symbol", "bulan"])
    port, kurva = uji_port(U, awal, akhir_data)
    tU = t_kluster(U) if len(U) else None
    s = spy[spy.index >= awal]
    spy_k = (s / s.iloc[0]).reindex(pd.date_range(awal, akhir_data, freq="D")).ffill().bfill()
    spy_m = metrik(spy_k)
    syarat = dict(sharpe=bool(port["sharpe"] >= spy_m["sharpe"]),
                  rata=bool(len(U) > 0 and U["net"].mean() > 0 and (tU or 0) >= 2),
                  maxdd=bool(port["maxdd"] >= spy_m["maxdd"]))
    lolos = all(syarat.values())
    final = pilih(E, akhir_data + pd.Timedelta(days=1), cache)
    # pembanding: semua kombinasi di luar sampel (hanya informasi, tidak dipakai untuk memilih)
    hasil = dict(dibuat=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 data=dict(saham=int(E["ticker"].nunique()), event=len(E), dari=str(spy.index[0].date()),
                           sampai=str(akhir_data.date())),
                 aturan=dict(rencana=[teks_rencana(i) for i in range(len(RENCANA))], susunan=SUSUNAN, filter=list(FILTER),
                             biaya_persen=BIAYA, maks_posisi=MAKS_POSISI, min_latih=MIN_LATIH),
                 per_tahun=per_tahun, oos=dict(dari=str(awal.date()), sampai=str(akhir_data.date()), portofolio=port,
                                               transaksi=len(U), rata=round(float(U["net"].mean()), 2) if len(U) else None,
                                               menang=round(float((U["net"] > 0).mean() * 100), 1) if len(U) else None,
                                               t=round(tU, 2) if tU is not None else None, spy=spy_m),
                 syarat=syarat, lolos=lolos, final=final, durasi_detik=round(time.time() - t0))
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "hasil.json"), "w", encoding="utf-8") as f:
        json.dump(hasil, f, ensure_ascii=False, indent=1, default=str)
    model = dict(dibuat=hasil["dibuat"], pakai=lolos, final=final,
                 rencana=RENCANA[final["rencana"]] if final else None,
                 teks=(f"{final['susunan']} · filter {final['filter']} · {teks_rencana(final['rencana'])}" if final else None),
                 putusan=("LOLOS" if lolos else "TIDAK LOLOS") + f" — di luar sampel {awal.date()} s/d {akhir_data.date()}: "
                 f"portofolio {port['total']:+.1f}% (Sharpe {port['sharpe']}, maks turun {port['maxdd']}%) vs SPY "
                 f"{spy_m['total']:+.1f}% (Sharpe {spy_m['sharpe']}, maks turun {spy_m['maxdd']}%)")
    with open(os.path.join(OUT, "model.json"), "w", encoding="utf-8") as f:
        json.dump(model, f, ensure_ascii=False, indent=1, default=str)
    kv = pd.DataFrame({"Sinyal saham (walk-forward)": kurva, "SPY beli & tahan": spy_k.reindex(kurva.index)})
    kv.resample("W").last().round(4).to_csv(os.path.join(OUT, "kurva.csv"))
    laporan(hasil, model)
    print(model["putusan"])
    return 0


def _p(x, nd=1):
    if x is None or (isinstance(x, float) and x != x):
        return "-"
    s = f"{abs(x):,.{nd}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return ("+" if x > 0 else "−" if x < 0 else "") + s


def laporan(H: dict, M: dict) -> None:
    O, P, S = H["oos"], H["oos"]["portofolio"], H["oos"]["spy"]
    L = [f"# Uji sinyal saham AS (S&P 500) — {H['dibuat'][:10]}", "",
         f"Aturan ditetapkan sebelum uji (lihat docstring `saham/backtest.py`). Data {H['data']['saham']} saham, "
         f"{H['data']['dari']} s/d {H['data']['sampai']}, {H['data']['event']} event beli.", "",
         f"## Putusan: **{'LOLOS → sinyal dikirim ke Telegram' if H['lolos'] else 'TIDAK LOLOS → hanya pantauan di halaman'}**", "",
         f"| Di luar sampel {O['dari']} s/d {O['sampai']} | Sinyal saham (maks {MAKS_POSISI} posisi) | SPY beli & tahan |",
         "|---|---|---|",
         f"| Total | {_p(P['total'])}% | {_p(S['total'])}% |",
         f"| Per tahun (CAGR) | {_p(P['cagr'])}% | {_p(S['cagr'])}% |",
         f"| Penurunan terdalam | {_p(P['maxdd'])}% | {_p(S['maxdd'])}% |",
         f"| Sharpe | {P['sharpe']} | {S['sharpe']} |",
         f"| Transaksi · menang · rata-rata bersih | {O['transaksi']} · {O['menang']}% · {_p(O['rata'], 2)}% (t {O['t']}) | — |", "",
         "Syarat: " + " · ".join(f"{k} {'✅' if v else '❌'}" for k, v in H["syarat"].items()), "",
         "| Tahun uji | Kombinasi terpilih dari data latih | Latih: transaksi · rata-rata · t |", "|---|---|---|"]
    for th, s in H["per_tahun"].items():
        L.append(f"| {th} | " + (f"{s['susunan']} · {s['filter']} · {teks_rencana(s['rencana'])} | {s['n']} · {_p(s['rata'], 2)}% · {s['t']}"
                                 if s else "— (tidak ada yang memenuhi) | —") + " |")
    L += ["", "Per tahun (portofolio vs SPY): " + " · ".join(f"{y} {_p(v)}% / {_p(S['per_tahun'].get(y))}%"
                                                         for y, v in P["per_tahun"].items()), "",
          f"Model sekarang (latih sampai {H['data']['sampai']}): {M['teks'] or '-'}", "",
          "Catatan: daftar saham = anggota S&P 500 saat ini (bias penyintas → hasil cenderung terlalu bagus). "
          "Biaya 0,2% per sisi, tanpa pajak. Statistik masa lalu, bukan jaminan."]
    with open(os.path.join(OUT, "LAPORAN.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tahap", choices=["data", "uji"], required=True)
    a = ap.parse_args()
    return tahap_data() if a.tahap == "data" else tahap_uji()


if __name__ == "__main__":
    sys.exit(main())
