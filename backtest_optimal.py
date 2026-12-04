#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OPTIMASI HASIL — rencana jual per jenis sinyal + jenis sinyal yang dipakai
==========================================================================
Pertanyaan: dengan sinyal yang sama (model pasar yang sekarang live), seberapa besar hasil bisa dinaikkan dengan
memilih rencana jual terbaik untuk tiap jenis sinyal dan menambah jenis sinyal lain — tanpa sekadar "mencocokkan"
data lama?

Tahap `data`  : candle harian Binance sejak 2020-01-01 untuk koin yang sama dengan uji model pasar
                → backtest_optimal/candle.csv.gz (disimpan di cabang data-optimal)
Tahap `model` : simulasikan ulang setiap sinyal model pasar dengan 36 rencana jual, lalu pilih secara walk-forward.

ATURAN YANG DITETAPKAN DI MUKA (ditulis & di-commit sebelum tahap model dijalankan)
  1. Sinyal, gerbang pasar (arah BTC + batas skor pasar per tahun) dan biaya SAMA dengan uji model pasar.
     Masuk di harga penutupan candle harian hari sinyal; target & batal pola sama dengan uji model pasar.
  2. Rencana jual yang boleh dipilih (36): TP1 3/5/8% × SL 8/12/15% × jual di TP1 50% atau 100% × maks 15/30 hari.
     Bila TP1 50%: sisa ke target pola (atau 2× TP1) dan stop loss pindah ke harga masuk. Batas pola dipakai bila lebih
     dekat dari SL. Rencana sekarang = TP1 5% · SL 12% · 50% · 30 hari.
  3. Walk-forward per tahun uji (2023 dst.), hanya dari sinyal yang sudah selesai sebelum tahun itu:
     a. untuk 🟢 radar, 🟩 awal Stage 2 dan 🔻 jual dulu (berurutan): tiap rencana dinilai dengan Sharpe portofolio latih
        (maks 5 posisi; saring 10 urutan acak, 3 terbaik dinilai ulang 25 urutan); rencana sekarang tetap dipakai kecuali
        ada yang Sharpe latihnya lebih tinggi > 0,10;
     b. jenis sinyal tambahan (tembus dasar, pullback Fibonacci, awal Stage 4, jebol puncak, 🔴 radar turun) dengan
        rencana sekarang: masuk bila menaikkan Sharpe portofolio latih ≥ 0,05 (berurutan, yang terbaik dulu).
  4. Putusan (di luar sampel 2023 dst., maks 5 posisi, median 100 urutan acak), pembanding = sistem sekarang:
     DIPASANG bila total > sekarang, Sharpe ≥ sekarang + 0,15, dan penurunan maksimum tidak lebih buruk dari
     sekarang − 5 poin. Bila tidak → laporan saja, radar tidak diubah.
  5. Hanya dilaporkan (tidak ikut putusan): satu rencana untuk semua sinyal sepanjang 2023 dst. (melihat ke belakang),
     jumlah posisi 3 / 10, tingkat menang.

Hasil: backtest_optimal/LAPORAN.md, hasil.json, model.json, kurva.csv
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import numpy as np
import pandas as pd

import backtest as BT
import backtest_pasar as BP
import backtest_perjam as BJ
import backtest_short as BS
import scanner as S
import siklus as SK
import strategi as ST

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backtest_optimal")
CANDLE = os.path.join(OUT, "candle.csv.gz")
INTI = ["radar_naik", "awal_stage2", "pantul_fib"]
PENDATANG = ["tembus_dasar", "pullback_fib", "awal_stage4", "jebol_puncak", "radar_turun"]
SISI = {"radar_naik": "long", "awal_stage2": "long", "pantul_fib": "short", "tembus_dasar": "long",
        "pullback_fib": "long", "awal_stage4": "short", "jebol_puncak": "short", "radar_turun": "short"}
NAMA = {"radar_naik": "🟢 Radar naik", "awal_stage2": "🟩 Awal Stage 2", "pantul_fib": "🔻 Jual dulu (pantulan Stage 4)",
        "tembus_dasar": "Tembus dasar", "pullback_fib": "Pullback Fibonacci", "awal_stage4": "Awal Stage 4",
        "jebol_puncak": "Jebol puncak", "radar_turun": "🔴 Radar turun"}
GRID = [dict(tp1_persen=tp, sl_persen=sl, porsi_tp1=po, maks_hari=mh)
        for tp, sl, po, mh in itertools.product((3, 5, 8), (8, 12, 15), (0.5, 1.0), (15, 30))]
BAWAAN = GRID.index(dict(tp1_persen=5, sl_persen=12, porsi_tp1=0.5, maks_hari=30))
TAHAN = max(g["maks_hari"] for g in GRID)
BENIH_SARING, BENIH_LATIH, TERBAIK = 10, 25, 3
TOLERANSI, TAMBAH, SELISIH_PAKAI = 0.10, 0.05, 0.15


def teks_rencana(g: dict) -> str:
    po = "jual semua di TP1" if g["porsi_tp1"] >= 1 else f"jual {g['porsi_tp1'] * 100:.0f}% di TP1"
    return f"TP1 {g['tp1_persen']:g}% · SL {g['sl_persen']:g}% · {po} · maks {g['maks_hari']} hari"


# --------------------------------------------------------------------------- #
# Tahap data
# --------------------------------------------------------------------------- #
def tahap_data(args) -> int:
    t0 = time.time()
    now = datetime.now(timezone.utc)
    koin = BJ.daftar_koin()
    bn = S.Binance()
    mulai = pd.Timestamp(args.mulai, tz="UTC")
    bag, gagal = [], []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(BP.harian_lengkap, bn, k[0], mulai): k for k in koin}
        for f in as_completed(futs):
            try:
                d = f.result()
                if len(d):
                    bag.append(d.assign(symbol=futs[f][0])[["symbol", "time", "open", "high", "low", "close", "volume"]])
                else:
                    gagal.append(futs[f][0])
            except Exception as e:
                gagal.append(futs[f][0])
                print("  ! gagal", futs[f][0], e)
    D = pd.concat(bag, ignore_index=True)
    D["tanggal"] = D["time"].dt.strftime("%Y-%m-%d")
    D = D.drop(columns="time").sort_values(["symbol", "tanggal"])
    os.makedirs(OUT, exist_ok=True)
    D.to_csv(CANDLE, index=False, compression="gzip")
    meta = dict(dibuat=now.isoformat(timespec="seconds"), dibuat_wib=S.now_wib_str(now), koin=int(D["symbol"].nunique()),
                gagal=gagal, baris=int(len(D)), dari=str(D["tanggal"].min()), sampai=str(D["tanggal"].max()),
                durasi_detik=round(time.time() - t0))
    with open(os.path.join(OUT, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    print(json.dumps(meta, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- #
# Simulasi ulang setiap sinyal dengan semua rencana
# --------------------------------------------------------------------------- #
def target_batal(strategi: str, o, h, l, c, F, t, pct: tuple | None):
    """Target & batal pola untuk satu sinyal — sama dengan uji model pasar."""
    if strategi in ("radar_naik", "radar_turun"):
        tp, bp = pct
        return (c[t] * (1 + tp / 100) if np.isfinite(tp) else None, c[t] * (1 + bp / 100) if np.isfinite(bp) else None)
    if strategi in ("awal_stage2", "tembus_dasar", "pullback_fib"):
        return SK.event_beli(o, h, l, c, F, t).get(strategi, (None, None))
    if strategi in ("awal_stage4", "jebol_puncak"):
        return SK.event_jual(o, h, l, c, F, t).get(strategi, (None, None))
    if strategi == "pantul_fib":          # rumus backtest_short (tanpa syarat Stage-4 lain; sinyalnya sudah tercatat)
        a = t - 59
        il = a + int(np.argmin(l[a:t + 1]))
        b = max(0, il - 90)
        ih = b + int(np.argmax(h[b:il + 1]))
        lo, hi = float(l[il]), float(h[ih])
        return lo, lo + (hi - lo) * 0.786
    return None, None


def sim_koin(job):
    """Satu koin: semua sinyalnya × semua rencana → (idx, net[36], hari[36])."""
    sym, d, sinyal, biaya, biaya_s = job
    o, h, l, c, v = (d[k].to_numpy(dtype=float) for k in ("open", "high", "low", "close", "volume"))
    pos = dict(zip(d["tanggal"].to_numpy(), range(len(d))))
    F = SK.hitung(o, h, l, c, v)
    out = []
    for idx, tgl, strat, pct in sinyal:
        t = pos.get(tgl)
        if t is None or t + 1 >= len(c):
            out.append((idx, None, None, None))
            continue
        arah = "naik" if SISI[strat] == "long" else "turun"
        tg, bt = target_batal(strat, o, h, l, c, F, t, pct)
        nets, haris = np.full(len(GRID), np.nan), np.zeros(len(GRID), dtype=np.int64)
        for k, g in enumerate(GRID):
            R = dict(ST.DEFAULT_RENCANA, mode="persen", **g)
            plan = ST.rencana(float(c[t]), arah, tg, bt, None, R)
            m = g["maks_hari"]
            x = ST.simulasi(plan, h[t + 1:t + 1 + m], l[t + 1:t + 1 + m], c[t + 1:t + 1 + m])
            nets[k] = ST.bersih(x["pnl"], biaya) if arah == "naik" else BS.bersih(x["pnl"], x["hari"], biaya_s)
            haris[k] = int(x["hari"])
        out.append((idx, nets, haris, (tg, bt)))
    return out


def simulasikan(U: pd.DataFrame, cfg: dict) -> tuple[np.ndarray, np.ndarray]:
    C = pd.read_csv(CANDLE)
    dr = pd.read_csv(os.path.join(BP.OUT, "radar.csv.gz"), usecols=["tanggal", "symbol", "kelas", "target_pct", "batal_pct"])
    dr["strategi"] = "radar_" + dr["kelas"]
    pct = {(r.tanggal, r.symbol, r.strategi): (r.target_pct, r.batal_pct) for r in dr.itertuples()}
    per = {s: g.reset_index(drop=True) for s, g in C.groupby("symbol")}
    jobs = []
    for sym, g in U.groupby("symbol"):
        if sym not in per:
            continue
        sig = [(i, r.tanggal, r.strategi, pct.get((r.tanggal, r.symbol, r.strategi), (np.nan, np.nan)) if r.strategi.startswith("radar") else None)
               for i, r in zip(g.index, g.itertuples())]
        jobs.append((sym, per[sym], sig, cfg.get("biaya"), dict(BS.BIAYA_KONS, **(cfg.get("biaya_short") or {}))))
    NET = np.full((len(U), len(GRID)), np.nan)
    HARI = np.zeros((len(U), len(GRID)), dtype=np.int64)
    loc = {ix: k for k, ix in enumerate(U.index)}
    with ProcessPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
        for res in ex.map(sim_koin, jobs, chunksize=1):
            for idx, nets, haris, _ in res:
                if nets is not None:
                    NET[loc[idx]], HARI[loc[idx]] = nets, haris
    return NET, HARI


# --------------------------------------------------------------------------- #
# Pemilihan walk-forward
# --------------------------------------------------------------------------- #
_NET = _HARI = None      # hasil simulasi semua sinyal × semua rencana (diisi di tahap_model)


def pasang(T: pd.DataFrame, pil: dict) -> pd.DataFrame:
    """Isi net/hari/keluar tiap sinyal sesuai rencana terpilih untuk strateginya. pil = {strategi: indeks GRID}."""
    T = T[T["strategi"].isin(pil)]
    k = T["strategi"].map(pil).to_numpy(dtype=np.int64)
    p = T["_pos"].to_numpy()
    out = T[["tanggal", "symbol", "strategi", "sisi", "ts", "bulan"]].copy()
    out["net"], out["hari"] = _NET[p, k], _HARI[p, k]
    out["keluar"] = out["ts"] + pd.to_timedelta(np.clip(out["hari"].to_numpy(), 1, None), unit="D")
    return out


def sharpe_latih(T: pd.DataFrame, awal, akhir, benih: int) -> float:
    if len(T) < BP.MIN_LATIH:
        return -9.0
    sh = [BP.metrik(BP.portofolio(T, awal, akhir, BP.MAKS_POSISI, b)["kurva"])["sharpe"] for b in range(benih)]
    sh = [x for x in sh if np.isfinite(x)]
    return float(np.median(sh)) if sh else -9.0


def _nilai(args):
    T, awal, akhir, benih = args
    return sharpe_latih(T, awal, akhir, benih)


def pilih_tahun(L: pd.DataFrame, awal, akhir, ex) -> dict:
    """L = sinyal latih yang sudah lolos gerbang pasar (semua jenis). → pilihan rencana & jenis sinyal tambahan."""
    pil = {s: BAWAAN for s in INTI}
    rinci = {}
    for s in INTI:
        if (L["strategi"] == s).sum() < BP.MIN_LATIH:
            rinci[s] = dict(alasan="sinyal latih kurang", pilih=BAWAAN)
            continue
        cand = [dict(pil, **{s: k}) for k in range(len(GRID))]
        sar = list(ex.map(_nilai, [(pasang(L, p), awal, akhir, BENIH_SARING) for p in cand]))
        top = sorted(range(len(GRID)), key=lambda k: -sar[k])[:TERBAIK]
        top = sorted(set(top) | {BAWAAN})
        hal = dict(zip(top, ex.map(_nilai, [(pasang(L, dict(pil, **{s: k})), awal, akhir, BENIH_LATIH) for k in top])))
        best = max(hal, key=lambda k: hal[k])
        pakai = best if hal[best] > hal[BAWAAN] + TOLERANSI else BAWAAN
        pil[s] = pakai
        rinci[s] = dict(pilih=pakai, sharpe_bawaan=round(hal[BAWAAN], 2), sharpe_terbaik=round(hal[best], 2), terbaik=best,
                        saring={str(k): round(sar[k], 2) for k in range(len(GRID))})
    # jenis sinyal tambahan (rencana sekarang), berurutan yang terbaik dulu
    dasar = sharpe_latih(pasang(L, pil), awal, akhir, BENIH_LATIH)
    tambah, coba = [], [p for p in PENDATANG if (L["strategi"] == p).sum() >= BP.MIN_LATIH]
    nilai_p = {}
    while coba:
        hasil = dict(zip(coba, ex.map(_nilai, [(pasang(L, dict(pil, **{q: BAWAAN for q in tambah + [p]})), awal, akhir, BENIH_LATIH)
                                                for p in coba])))
        nilai_p.update({p: round(v, 2) for p, v in hasil.items()})
        p = max(hasil, key=lambda q: hasil[q])
        if hasil[p] < dasar + TAMBAH:
            break
        tambah.append(p)
        dasar = hasil[p]
        coba.remove(p)
    return dict(rencana=pil, tambah=tambah, rinci=rinci, sharpe_latih=round(dasar, 2), pendatang=nilai_p)


def f_p(r: dict) -> str:
    if not r.get("transaksi"):
        return "tidak ada transaksi"
    return f"{r['total']:+.1f}% · maks turun {r['maxdd']:.1f}% · Sharpe {r['sharpe']} · menang {r['menang']}% · {r['transaksi']} transaksi"


def lolos(baru: dict, dasar: dict) -> bool:
    return bool(baru["total"] > dasar["total"] and baru["sharpe"] >= dasar["sharpe"] + SELISIH_PAKAI
                and baru["maxdd"] >= dasar["maxdd"] - 5)


def tahap_model(args) -> int:
    t0 = time.time()
    cfg = S.load_config()
    if not os.path.exists(CANDLE):
        print("backtest_optimal/candle.csv.gz belum ada — jalankan tahap data dulu")
        return 1
    T, ph = BP.muat_sinyal(cfg)
    U = T[~T["meme"] & T["strategi"].isin(INTI + PENDATANG)].copy()
    NET, HARI = simulasikan(U, cfg)
    ok = ~np.isnan(NET).any(axis=1)
    cek = np.abs(NET[ok, BAWAAN] - U["net"].to_numpy()[ok])
    H = dict(versi=1, dibuat=datetime.now(timezone.utc).isoformat(timespec="seconds"), grid=[teks_rencana(g) for g in GRID],
             bawaan=BAWAAN, cek=dict(sinyal=int(len(U)), tersimulasi=int(ok.sum()), sama=round(float((cek < 0.02).mean() * 100), 2),
                                     selisih_rata=round(float(cek.mean()), 4),
                                     per_strategi={s: round(float((cek[(U["strategi"].to_numpy()[ok] == s)] < 0.02).mean() * 100), 1)
                                                   for s in INTI + PENDATANG if (U["strategi"].to_numpy()[ok] == s).any()}))
    H["dibuat_wib"] = S.now_wib_str(datetime.now(timezone.utc))
    print("cek simulasi ulang:", H["cek"], f"{time.time() - t0:.0f} dtk", flush=True)
    global _NET, _HARI
    U = U[ok].copy()
    _NET, _HARI = NET[ok], HARI[ok]
    U["_pos"] = np.arange(len(U))
    U["net"], U["hari"] = _NET[:, BAWAAN], _HARI[:, BAWAAN]
    U["keluar"] = U["ts"] + pd.to_timedelta(U["hari"].clip(lower=1), unit="D")

    akhir = U["ts"].max()
    tahun_uji = list(range(2023, int(akhir.year) + 1))
    a0, a1 = pd.Timestamp(f"{tahun_uji[0]}-01-01"), akhir + pd.Timedelta(days=31)
    awal_latih = U["ts"].min()
    bag_d, bag_b, H["walk"] = [], [], {}
    with ProcessPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
        for th in tahun_uji:
            m = pd.Timestamp(f"{th}-01-01")
            sel = BP.pilih_v2(U[(U["keluar"] < m) & U["strategi"].isin(INTI)], awal_latih, m)
            batas = {s: int(sel[s]["batas"]) for s in ("long", "short")}
            gate = lambda d: pd.concat([BP.gerbang(d[d["strategi"].map(SISI) == s], s, batas[s]) for s in ("long", "short")])  # noqa: E731
            L = gate(U[U["keluar"] < m])
            p = pilih_tahun(L, awal_latih, m, ex)
            uji = gate(U[(U["ts"] >= m) & (U["ts"] <= min(pd.Timestamp(f"{th}-12-31"), akhir))])
            bag_d.append(pasang(uji, {s: BAWAAN for s in INTI}))
            bag_b.append(pasang(uji, dict(p["rencana"], **{q: BAWAAN for q in p["tambah"]})))
            H["walk"][str(th)] = dict(batas=batas, rencana={s: teks_rencana(GRID[k]) for s, k in p["rencana"].items()},
                                      rencana_idx=p["rencana"], tambah=p["tambah"], sharpe_latih=p["sharpe_latih"],
                                      pendatang=p["pendatang"], rinci={s: {k: v for k, v in r.items() if k != "saring"} for s, r in p["rinci"].items()})
            print(f"  {th}: {H['walk'][str(th)]['rencana']} + {p['tambah']} · {time.time() - t0:.0f} dtk", flush=True)
        Td, Tb = pd.concat(bag_d), pd.concat(bag_b)
        kol = ["tanggal", "symbol", "strategi", "net", "hari", "ts", "keluar"]
        DS, OP = "Sistem sekarang (rencana TP1 5% · SL 12% · 50% · 30 hari)", "Hasil optimasi (walk-forward)"
        rd, rb = BP.uji_portofolio(Td[kol], a0, a1), BP.uji_portofolio(Tb[kol], a0, a1)
        kurva = {DS: rd.pop("_kurva"), OP: rb.pop("_kurva")}
        pas = dict(benih=BP.BENIH, total_lebih_baik=int((np.array(rb["_total"]) > np.array(rd["_total"])).sum()),
                   sharpe_lebih_baik=int((np.array(rb["_sharpe"]) > np.array(rd["_sharpe"])).sum()),
                   maxdd_lebih_baik=int((np.array(rb["_maxdd"]) > np.array(rd["_maxdd"])).sum()))
        bersih_ = lambda r: {k: v for k, v in r.items() if not k.startswith("_")}  # noqa: E731
        H["oos"] = dict(dari=str(a0.date()), sampai=str(akhir.date()), portofolio={DS: bersih_(rd), OP: bersih_(rb)}, berpasangan=pas,
                        per_strategi={s: dict(sekarang=BP.ringkas(Td[Td["strategi"] == s]), optimasi=BP.ringkas(Tb[Tb["strategi"] == s]))
                                      for s in INTI + PENDATANG if (Tb["strategi"] == s).any() or (Td["strategi"] == s).any()})
        # hanya dilaporkan: jumlah posisi 3 / 10
        H["slot"] = {}
        for mk in (3, 10):
            x, y = BP.uji_portofolio(Td[kol], a0, a1, mk), BP.uji_portofolio(Tb[kol], a0, a1, mk)
            H["slot"][str(mk)] = dict(sekarang=bersih_(x), optimasi=bersih_(y))
        # hanya dilaporkan: satu rencana untuk semua sinyal inti sepanjang masa uji (melihat ke belakang)
        uji_all = []
        for th in tahun_uji:
            m = pd.Timestamp(f"{th}-01-01")
            b = H["walk"][str(th)]["batas"]
            d = U[(U["ts"] >= m) & (U["ts"] <= min(pd.Timestamp(f"{th}-12-31"), akhir)) & U["strategi"].isin(INTI)]
            uji_all.append(pd.concat([BP.gerbang(d[d["strategi"].map(SISI) == s], s, b[s]) for s in ("long", "short")]))
        Tu = pd.concat(uji_all)
        H["tetap"] = {}
        res = list(ex.map(_nilai_lengkap, [(pasang(Tu, {s: k for s in INTI})[kol], a0, a1) for k in range(len(GRID))]))
        for k, r in enumerate(res):
            H["tetap"][str(k)] = dict(rencana=teks_rencana(GRID[k]), **r)
        # model akhir: dilatih dari semua data
        sel = BP.pilih_v2(U[U["strategi"].isin(INTI)], awal_latih, a1)
        batas = {s: int(sel[s]["batas"]) for s in ("long", "short")}
        Lall = pd.concat([BP.gerbang(U[U["strategi"].map(SISI) == s], s, batas[s]) for s in ("long", "short")])
        fin = pilih_tahun(Lall, awal_latih, a1, ex)
    pakai = lolos(rb, rd)
    H["putusan"] = dict(pakai=pakai, alasan=f"di luar sampel {H['oos']['dari']} s/d {H['oos']['sampai']}: optimasi {f_p(rb)} — sekarang {f_p(rd)}")
    model = dict(versi=1, dibuat=H["dibuat"], dibuat_wib=H["dibuat_wib"], pakai=pakai, putusan=H["putusan"]["alasan"],
                 rencana={s: dict(GRID[k], idx=k, teks=teks_rencana(GRID[k])) for s, k in fin["rencana"].items()},
                 tambah=fin["tambah"], uji={s: H["oos"]["per_strategi"].get(s, {}).get("optimasi") for s in INTI})
    H["model"] = model

    # ---------- laporan ----------
    def f_r(r):
        return f"{r['rata']:+.2f}% · menang {r['menang']}% ({r['n']})" if r and r.get("n") else "-"
    L = ["# 🚀 Optimasi Hasil — rencana jual per jenis sinyal + jenis sinyal tambahan", "",
         f"Dibuat {H['dibuat_wib']} · {len(U):,} sinyal (bukan meme) disimulasikan ulang dengan {len(GRID)} rencana jual · "
         f"cek: {H['cek']['sama']}% sinyal hasil rencana sekarang sama dengan uji model pasar", "",
         "## Putusan", "",
         f"**{'✅ DIPASANG ke radar' if pakai else '❌ Tidak dipasang — tidak cukup lebih baik dari sistem sekarang'}.**", "",
         f"- Hasil optimasi (walk-forward): {f_p(rb)}", f"- Sistem sekarang: {f_p(rd)}",
         f"- Syarat (ditetapkan di muka): total > sekarang, Sharpe ≥ sekarang + {SELISIH_PAKAI}, maks turun tidak lebih buruk dari sekarang − 5 poin.",
         f"- Berpasangan ({pas['benih']} urutan acak yang sama): optimasi lebih tinggi totalnya di {pas['total_lebih_baik']}, Sharpe di "
         f"{pas['sharpe_lebih_baik']}, penurunan maksimum lebih kecil di {pas['maxdd_lebih_baik']}.", "",
         f"## Portofolio di luar sampel ({H['oos']['dari']} s/d {H['oos']['sampai']}, maks 5 posisi, median 100 urutan acak)", "",
         "| Susunan | Total | Per tahun | Maks turun | Sharpe | Transaksi | Menang | Rata-rata |", "|---|---|---|---|---|---|---|---|"]
    for nm, r in H["oos"]["portofolio"].items():
        pt = " · ".join(f"{y}: {v:+.0f}%" for y, v in r["per_tahun"].items())
        L.append(f"| {nm} | **{r['total']:+.1f}%** ({r['total_min']:+.0f}…{r['total_maks']:+.0f}) | {pt} | {r['maxdd']:.1f}% | {r['sharpe']} | "
                 f"{r['transaksi']} dari {r['kandidat']} | {r['menang']}% | {r['rata']:+.2f}% |")
    L += ["", "### Pilihan tiap tahun uji (hanya dari data sebelum tahun itu)", "",
          "| Tahun | " + " | ".join(NAMA[s] for s in INTI) + " | Jenis tambahan | Sharpe latih |", "|---|---|---|---|---|---|"]
    for th, w in H["walk"].items():
        L.append(f"| {th} | " + " | ".join(w["rencana"][s] + (" (sekarang)" if w["rencana_idx"][s] == BAWAAN else "") for s in INTI)
                 + f" | {', '.join(NAMA[q] for q in w['tambah']) or '-'} | {w['sharpe_latih']} |")
    L += ["", "### Per jenis sinyal di luar sampel", "", "| Jenis | Sekarang | Optimasi |", "|---|---|---|"]
    for s, x in H["oos"]["per_strategi"].items():
        L.append(f"| {NAMA[s]} | {f_r(x['sekarang'])} | {f_r(x['optimasi'])} |")
    L += ["", "### Jumlah posisi (hanya dilaporkan)", "", "| Maks posisi | Sekarang | Optimasi |", "|---|---|---|"]
    for mk, x in H["slot"].items():
        L.append(f"| {mk} | {f_p(x['sekarang'])} | {f_p(x['optimasi'])} |")
    top = sorted(H["tetap"].values(), key=lambda r: -r["sharpe"])[:8]
    L += ["", "### Satu rencana untuk semua sinyal sepanjang 2023 dst. — 8 teratas (MELIHAT KE BELAKANG, hanya penjelasan)", "",
          "| Rencana | Total | Maks turun | Sharpe | Menang |", "|---|---|---|---|---|"]
    L += [f"| {r['rencana']}{' (sekarang)' if r['rencana'] == teks_rencana(GRID[BAWAAN]) else ''} | {r['total']:+.1f}% | {r['maxdd']:.1f}% | {r['sharpe']} | {r['menang']}% |" for r in top]
    rs = H["tetap"][str(BAWAAN)]
    L += [f"| {rs['rencana']} (sekarang) | {rs['total']:+.1f}% | {rs['maxdd']:.1f}% | {rs['sharpe']} | {rs['menang']}% |", "",
          "## Model akhir (dilatih dari semua data; dipakai radar hanya bila putusan = dipasang)", ""]
    L += [f"- {NAMA[s]}: {model['rencana'][s]['teks']}" for s in INTI]
    L += [f"- Jenis sinyal tambahan: {', '.join(NAMA[q] for q in model['tambah']) or 'tidak ada'}", "",
          "## Catatan jujur", "",
          "- Tahun 2023–2026 sudah sering dilihat di uji-uji sebelumnya; walk-forward mengurangi tetapi tidak menghapus bias itu.",
          "- Tabel 'satu rencana untuk semua sinyal' memilih yang terbaik setelah melihat hasil — angka teratasnya terlalu optimis.",
          "- Daftar koin = koin top CMC saat ini; untung-rugi dicatat saat posisi ditutup; masuk di harga penutupan harian.",
          "- Aturan & syarat ditulis sebelum tahap model dijalankan. Statistik masa lalu, bukan jaminan. Bukan ajakan beli/jual."]
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "LAPORAN.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    with open(os.path.join(OUT, "hasil.json"), "w", encoding="utf-8") as f:
        json.dump(BT._json_safe(H), f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "model.json"), "w", encoding="utf-8") as f:
        json.dump(BT._json_safe(model), f, ensure_ascii=False, indent=1)
    kv = pd.DataFrame(kurva)
    kv.index.name = "tanggal"
    kv.round(4).to_csv(os.path.join(OUT, "kurva.csv"))
    step = os.environ.get("GITHUB_STEP_SUMMARY")
    if step:
        with open(step, "a", encoding="utf-8") as f:
            f.write("\n".join(L) + "\n")
    print("\n".join(L))
    print(f"selesai {time.time() - t0:.0f} dtk")
    return 0


def _nilai_lengkap(args):
    T, awal, akhir = args
    r = BP.uji_portofolio(T, awal, akhir)
    return dict(total=r["total"], maxdd=r["maxdd"], sharpe=r["sharpe"], menang=r["menang"], transaksi=r["transaksi"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tahap", choices=["data", "model", "semua"], nargs="?", default="semua")
    ap.add_argument("--mulai", default="2020-01-01")
    args = ap.parse_args()
    if args.tahap in ("data", "semua"):
        rc = tahap_data(args)
        if rc:
            return rc
    if args.tahap in ("model", "semua"):
        return tahap_model(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
