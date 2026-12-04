#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OPTIMASI BELI JANGKA MENENGAH — cara keluar untuk posisi beli yang ditahan berminggu-minggu sampai bulanan
=========================================================================================================
Pertanyaan: kalau sinyal BELI radar (dengan gerbang model pasar yang sekarang) ditahan jangka menengah, cara keluar
mana yang memberi untung terbesar tanpa penurunan yang jauh lebih dalam?

Memakai candle harian dari cabang data-optimal (backtest_optimal/candle.csv.gz) dan sinyal uji model pasar.

ATURAN YANG DITETAPKAN DI MUKA (ditulis & di-commit sebelum dijalankan)
  1. Hanya sisi BELI: 🟢 radar naik & 🟩 awal Stage 2 (inti), tembus dasar & pullback Fibonacci (boleh ditambahkan).
     Gerbang pasar = model pasar (BTC tren naik + batas skor pasar per tahun, sama dengan uji model pasar).
     Masuk di harga penutupan candle harian hari sinyal; biaya & pajak sama dengan uji lain. Meme coin tidak ikut.
  2. Cara keluar yang boleh dipilih (102):
       A. Target bertahap (72): TP1 10/15/20/30% × SL 12/15/20% × jual 50% atau semua di TP1 × maks 60/90/180 hari
          (bila 50%: sisa ke 2× TP1 / target pola, stop loss pindah ke harga beli).
       B. Trailing stop (12): jual bila harga tutup turun 15/20/25/30% dari penutupan tertinggi sejak beli;
          SL awal 12/15/20%; maks 180 hari.
       C. Ikuti tren (18): jual bila harga tutup di bawah MA20/50/100 selama 1 atau 2 hari (setelah minimal 5 hari);
          SL awal 12/15/20%; maks 180 hari.
     Pembanding = rencana sekarang (TP1 5% · SL 12% · jual 50% · maks 30 hari).
  3. Walk-forward per tahun uji (2023 dst.), hanya dari sinyal beli yang sudah selesai sebelum tahun itu, portofolio
     beli saja maks 5 posisi: untuk 🟢, 🟩, lalu tembus dasar & pullback (berurutan) pilih cara keluar dengan TOTAL
     untung latih tertinggi (median 25 urutan acak; saring 10 urutan, 5 terbaik dinilai ulang) asalkan penurunan
     maksimum latihnya tidak lebih buruk dari susunan sebelum langkah itu − 10 poin. Jenis tambahan hanya dipakai bila
     dengan cara keluar terbaiknya total latih naik.
  4. Putusan (di luar sampel 2023 dst., beli saja, maks 5 posisi, median 100 urutan acak):
     DIPASANG bila total > rencana sekarang DAN penurunan maksimum tidak lebih buruk dari rencana sekarang − 10 poin.
  5. Hanya dilaporkan: beli & tahan BTC di periode yang sama, satu cara keluar untuk semua (melihat ke belakang),
     lama memegang posisi, maks posisi 3 / 10.
  Posisi yang belum selesai di akhir data ditutup di harga terakhir.

Hasil: backtest_menengah/LAPORAN.md, hasil.json, model.json, kurva.csv
"""
from __future__ import annotations

import itertools
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone

import numpy as np
import pandas as pd

import backtest as BT
import backtest_optimal as BO
import backtest_pasar as BP
import scanner as S
import siklus as SK
import strategi as ST

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backtest_menengah")
INTI = ["radar_naik", "awal_stage2"]
TAMBAHAN = ["tembus_dasar", "pullback_fib"]
NAMA = {"radar_naik": "🟢 Radar naik", "awal_stage2": "🟩 Awal Stage 2", "tembus_dasar": "Tembus dasar", "pullback_fib": "Pullback Fibonacci"}
MAKS = 180
MIN_HARI_TREN = 5
KELUAR = [dict(jenis="rencana", tp1=5, sl=12, porsi=0.5, maks=30)]          # indeks 0 = rencana sekarang
KELUAR += [dict(jenis="rencana", tp1=tp, sl=sl, porsi=po, maks=mh)
           for tp, sl, po, mh in itertools.product((10, 15, 20, 30), (12, 15, 20), (0.5, 1.0), (60, 90, 180))]
KELUAR += [dict(jenis="trailing", jarak=x, sl=sl, maks=MAKS) for x, sl in itertools.product((15, 20, 25, 30), (12, 15, 20))]
KELUAR += [dict(jenis="tren", ma=k, sl=sl, konf=kf, maks=MAKS) for k, sl, kf in itertools.product((20, 50, 100), (12, 15, 20), (1, 2))]
SEKARANG = 0
BENIH_SARING, BENIH_LATIH, TERBAIK = 10, 25, 5
BATAS_DD = 10.0


def teks(k: dict) -> str:
    if k["jenis"] == "rencana":
        po = "jual semua di TP1" if k["porsi"] >= 1 else f"jual 50% di +{k['tp1']}%, sisa di +{2 * k['tp1']}%"
        return f"TP1 +{k['tp1']}% · SL −{k['sl']}% · {po} · maks {k['maks']} hari"
    if k["jenis"] == "trailing":
        return f"Trailing stop {k['jarak']}% dari harga tertinggi · SL awal −{k['sl']}% · maks {k['maks']} hari"
    return (f"Ikuti tren: jual bila tutup di bawah MA{k['ma']}{' 2 hari' if k['konf'] == 2 else ''} · SL awal −{k['sl']}% · "
            f"maks {k['maks']} hari")


# --------------------------------------------------------------------------- #
# Simulasi cara keluar (beli)
# --------------------------------------------------------------------------- #
def sim_trailing(e, l, c, jarak, sl):
    stop, puncak = e * (1 - sl / 100), e
    for i in range(len(c)):
        if l[i] <= stop:
            return (stop / e - 1) * 100, i + 1
        puncak = max(puncak, c[i])
        if c[i] <= puncak * (1 - jarak / 100):
            return (c[i] / e - 1) * 100, i + 1
    return ((c[-1] / e - 1) * 100, len(c)) if len(c) else (0.0, 0)


def sim_tren(e, l, c, ma, sl, konf):
    stop, bawah = e * (1 - sl / 100), 0
    for i in range(len(c)):
        if l[i] <= stop:
            return (stop / e - 1) * 100, i + 1
        if i + 1 >= MIN_HARI_TREN and np.isfinite(ma[i]) and c[i] < ma[i]:
            bawah += 1
            if bawah >= konf:
                return (c[i] / e - 1) * 100, i + 1
        else:
            bawah = 0
    return ((c[-1] / e - 1) * 100, len(c)) if len(c) else (0.0, 0)


def sim_koin(job):
    sym, d, sinyal, biaya = job
    o, h, l, c, v = (d[k].to_numpy(dtype=float) for k in ("open", "high", "low", "close", "volume"))
    pos = dict(zip(d["tanggal"].to_numpy(), range(len(d))))
    F = SK.hitung(o, h, l, c, v)
    cs = pd.Series(c)
    MA = {k: cs.rolling(k).mean().to_numpy() for k in (20, 50, 100)}
    out = []
    for idx, tgl, strat, pct in sinyal:
        t = pos.get(tgl)
        if t is None or t + 1 >= len(c):
            out.append((idx, None, None))
            continue
        tg, bt = BO.target_batal(strat, o, h, l, c, F, t, pct)
        e = float(c[t])
        nets, haris = np.zeros(len(KELUAR)), np.zeros(len(KELUAR), dtype=np.int64)
        for j, k in enumerate(KELUAR):
            a, b = t + 1, t + 1 + k["maks"]
            if k["jenis"] == "rencana":
                R = dict(ST.DEFAULT_RENCANA, mode="persen", tp1_persen=k["tp1"], sl_persen=k["sl"], porsi_tp1=k["porsi"], maks_hari=k["maks"])
                x = ST.simulasi(ST.rencana(e, "naik", tg, bt, None, R), h[a:b], l[a:b], c[a:b])
                p, hr = x["pnl"], x["hari"]
            elif k["jenis"] == "trailing":
                p, hr = sim_trailing(e, l[a:b], c[a:b], k["jarak"], k["sl"])
            else:
                p, hr = sim_tren(e, l[a:b], c[a:b], MA[k["ma"]][a:b], k["sl"], k["konf"])
            nets[j], haris[j] = ST.bersih(p, biaya), max(int(hr), 1)
        out.append((idx, nets, haris))
    return out


def simulasikan(U: pd.DataFrame, cfg: dict):
    C = pd.read_csv(BO.CANDLE)
    dr = pd.read_csv(os.path.join(BP.OUT, "radar.csv.gz"), usecols=["tanggal", "symbol", "kelas", "target_pct", "batal_pct"])
    dr["strategi"] = "radar_" + dr["kelas"]
    pct = {(r.tanggal, r.symbol, r.strategi): (r.target_pct, r.batal_pct) for r in dr.itertuples()}
    per = {s: g.reset_index(drop=True) for s, g in C.groupby("symbol")}
    jobs = [(sym, per[sym], [(i, r.tanggal, r.strategi, pct.get((r.tanggal, r.symbol, r.strategi), (np.nan, np.nan))
                               if r.strategi.startswith("radar") else None) for i, r in zip(g.index, g.itertuples())], cfg.get("biaya"))
            for sym, g in U.groupby("symbol") if sym in per]
    NET = np.full((len(U), len(KELUAR)), np.nan)
    HARI = np.zeros((len(U), len(KELUAR)), dtype=np.int64)
    loc = {ix: k for k, ix in enumerate(U.index)}
    with ProcessPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
        for res in ex.map(sim_koin, jobs, chunksize=1):
            for idx, nets, haris in res:
                if nets is not None:
                    NET[loc[idx]], HARI[loc[idx]] = nets, haris
    return NET, HARI


# --------------------------------------------------------------------------- #
# Pemilihan walk-forward
# --------------------------------------------------------------------------- #
_NET = _HARI = None


def pasang(T: pd.DataFrame, pil: dict) -> pd.DataFrame:
    T = T[T["strategi"].isin([s for s, k in pil.items() if k is not None])]
    k = T["strategi"].map(pil).to_numpy(dtype=np.int64)
    p = T["_pos"].to_numpy()
    out = T[["tanggal", "symbol", "strategi", "ts", "bulan"]].copy()
    out["net"], out["hari"] = _NET[p, k], _HARI[p, k]
    out["keluar"] = out["ts"] + pd.to_timedelta(out["hari"].to_numpy(), unit="D")
    return out


def nilai(args):
    T, a, b, benih = args
    if len(T) < BP.MIN_LATIH:
        return dict(total=-1e9, maxdd=-100.0)
    ms = [BP.metrik(BP.portofolio(T, a, b, BP.MAKS_POSISI, s)["kurva"]) for s in range(benih)]
    return dict(total=float(np.median([m["total"] for m in ms])), maxdd=float(np.median([m["maxdd"] for m in ms])))


def pilih_tahun(L: pd.DataFrame, a, b, ex) -> dict:
    pil = {s: SEKARANG for s in INTI}
    pil.update({s: None for s in TAMBAHAN})
    rinci = {}
    for s in INTI + TAMBAHAN:
        if (L["strategi"] == s).sum() < BP.MIN_LATIH:
            rinci[s] = dict(alasan="sinyal latih kurang")
            continue
        dasar = nilai((pasang(L, pil), a, b, BENIH_LATIH))
        sar = list(ex.map(nilai, [(pasang(L, dict(pil, **{s: j})), a, b, BENIH_SARING) for j in range(len(KELUAR))]))
        top = sorted(range(len(KELUAR)), key=lambda j: -sar[j]["total"])[:TERBAIK]
        top = sorted(set(top) | ({SEKARANG} if s in INTI else set()))
        hal = dict(zip(top, ex.map(nilai, [(pasang(L, dict(pil, **{s: j})), a, b, BENIH_LATIH) for j in top])))
        layak = [j for j in top if hal[j]["maxdd"] >= dasar["maxdd"] - BATAS_DD]
        if layak:
            j = max(layak, key=lambda q: hal[q]["total"])
            if s in INTI or hal[j]["total"] > dasar["total"]:
                pil[s] = j
        rinci[s] = dict(pilih=pil[s], dasar=dict(total=round(dasar["total"], 1), maxdd=round(dasar["maxdd"], 1)),
                        terbaik={str(j): dict(total=round(v["total"], 1), maxdd=round(v["maxdd"], 1)) for j, v in hal.items()})
    return dict(pil=pil, rinci=rinci)


def btc_tahan(a0, a1) -> dict:
    C = pd.read_csv(BO.CANDLE)
    b = C[C["symbol"] == "BTCUSDT"].set_index(pd.to_datetime(C.loc[C["symbol"] == "BTCUSDT", "tanggal"]))["close"]
    k = b[(b.index >= a0) & (b.index <= a1)]
    k = k / k.iloc[0]
    k = k.reindex(pd.date_range(a0, a1, freq="D")).ffill().bfill()
    return BP.metrik(k)


def tahap_model() -> int:
    global _NET, _HARI
    t0 = time.time()
    cfg = S.load_config()
    if not os.path.exists(BO.CANDLE):
        print("backtest_optimal/candle.csv.gz belum ada — ambil dari cabang data-optimal")
        return 1
    T, ph = BP.muat_sinyal(cfg)
    U = T[~T["meme"] & T["strategi"].isin(BO.INTI + TAMBAHAN)].copy()          # termasuk 🔻 untuk memilih gerbang pasar
    B = U[U["strategi"].isin(INTI + TAMBAHAN)].copy()
    NET, HARI = simulasikan(B, cfg)
    ok = ~np.isnan(NET).any(axis=1)
    cek = np.abs(NET[ok, SEKARANG] - B["net"].to_numpy()[ok])
    B = B[ok].copy()
    _NET, _HARI = NET[ok], HARI[ok]
    B["_pos"] = np.arange(len(B))
    print(f"{len(B)} sinyal beli × {len(KELUAR)} cara keluar · cek rencana sekarang: {(cek < 0.06).mean() * 100:.1f}% sama · {time.time() - t0:.0f} dtk", flush=True)
    akhir = B["ts"].max()
    tahun_uji = list(range(2023, int(akhir.year) + 1))
    akhir_candle = pd.Timestamp(pd.read_csv(BO.CANDLE, usecols=["tanggal"])["tanggal"].max())
    a0, a1 = pd.Timestamp(f"{tahun_uji[0]}-01-01"), akhir_candle + pd.Timedelta(days=1)
    aw = B["ts"].min()
    H = dict(versi=1, dibuat=datetime.now(timezone.utc).isoformat(timespec="seconds"), dibuat_wib=S.now_wib_str(datetime.now(timezone.utc)),
             keluar=[teks(k) for k in KELUAR], cek=dict(sinyal=int(len(B)), sama=round(float((cek < 0.06).mean() * 100), 1)))
    bag_d, bag_b, H["walk"] = [], [], {}
    keluar_d = lambda d: d["ts"] + pd.to_timedelta(d["hari"].clip(lower=1), unit="D")  # noqa: E731
    with ProcessPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
        for th in tahun_uji:
            m = pd.Timestamp(f"{th}-01-01")
            sel = BP.pilih_v2(U[(U["keluar"] < m) & U["strategi"].isin(BO.INTI)], U["ts"].min(), m)
            cap = int(sel["long"]["batas"])
            Bl = BP.gerbang(B, "long", cap)
            Bl_latih = Bl[keluar_d(Bl.assign(hari=_HARI[Bl["_pos"].to_numpy(), SEKARANG])) < m]
            # latih: hanya sinyal yang SUDAH selesai sebelum tahun uji dengan cara keluar terpanjang
            Bl_latih = Bl_latih[Bl_latih["ts"] + pd.Timedelta(days=MAKS) < m]
            p = pilih_tahun(Bl_latih, aw, m, ex)
            uji = Bl[(Bl["ts"] >= m) & (Bl["ts"] <= min(pd.Timestamp(f"{th}-12-31"), akhir))]
            bag_d.append(pasang(uji, dict({s: SEKARANG for s in INTI}, **{s: None for s in TAMBAHAN})))
            bag_b.append(pasang(uji, p["pil"]))
            H["walk"][str(th)] = dict(batas=cap, pilih={s: (teks(KELUAR[j]) if j is not None else None) for s, j in p["pil"].items()},
                                      idx=p["pil"], rinci=p["rinci"])
            print(f"  {th}: " + " | ".join(f"{s}: {teks(KELUAR[j]) if j is not None else '-'}" for s, j in p["pil"].items()) + f" · {time.time() - t0:.0f} dtk", flush=True)
        Td, Tb = pd.concat(bag_d), pd.concat(bag_b)
        kol = ["tanggal", "symbol", "strategi", "net", "hari", "ts", "keluar"]
        NS, NM = "Rencana sekarang (TP1 5% · SL 12% · maks 30 hari)", "Jangka menengah (walk-forward)"
        rd, rb = BP.uji_portofolio(Td[kol], a0, a1), BP.uji_portofolio(Tb[kol], a0, a1)
        kurva = {NS: rd.pop("_kurva"), NM: rb.pop("_kurva")}
        pas = dict(total_lebih_baik=int((np.array(rb["_total"]) > np.array(rd["_total"])).sum()),
                   maxdd_lebih_baik=int((np.array(rb["_maxdd"]) > np.array(rd["_maxdd"])).sum()))
        bersih_ = lambda r: {k: v for k, v in r.items() if not k.startswith("_")}  # noqa: E731
        btc = btc_tahan(a0, akhir_candle)
        H["oos"] = dict(dari=str(a0.date()), sampai=str(akhir.date()), portofolio={NS: bersih_(rd), NM: bersih_(rb)}, berpasangan=pas,
                        btc=btc, per_strategi={s: dict(sekarang=BP.ringkas(Td[Td["strategi"] == s]), menengah=BP.ringkas(Tb[Tb["strategi"] == s]),
                                                       hari_sekarang=round(float(Td.loc[Td["strategi"] == s, "hari"].mean()), 0) if (Td["strategi"] == s).any() else None,
                                                       hari_menengah=round(float(Tb.loc[Tb["strategi"] == s, "hari"].mean()), 0) if (Tb["strategi"] == s).any() else None)
                                               for s in INTI + TAMBAHAN})
        H["slot"] = {str(mk): dict(sekarang=bersih_(BP.uji_portofolio(Td[kol], a0, a1, mk)), menengah=bersih_(BP.uji_portofolio(Tb[kol], a0, a1, mk)))
                     for mk in (3, 10)}
        # satu cara keluar untuk semua sinyal inti (melihat ke belakang)
        uji_inti = pd.concat([BP.gerbang(B[(B["ts"] >= pd.Timestamp(f"{th}-01-01")) & (B["ts"] <= min(pd.Timestamp(f"{th}-12-31"), akhir))
                                           & B["strategi"].isin(INTI)], "long", w["batas"]) for th, w in ((int(t), w) for t, w in H["walk"].items())])
        res = list(ex.map(_lengkap, [(pasang(uji_inti, {s: j for s in INTI})[kol], a0, a1) for j in range(len(KELUAR))]))
        H["tetap"] = {str(j): dict(keluar=teks(KELUAR[j]), **r) for j, r in enumerate(res)}
        # model akhir
        sel = BP.pilih_v2(U[U["strategi"].isin(BO.INTI)], U["ts"].min(), a1)
        cap = int(sel["long"]["batas"])
        Bl = BP.gerbang(B, "long", cap)
        fin = pilih_tahun(Bl[Bl["ts"] + pd.Timedelta(days=MAKS) <= akhir], aw, akhir, ex)
    pakai = bool(rb["total"] > rd["total"] and rb["maxdd"] >= rd["maxdd"] - BATAS_DD)
    f_p = BO.f_p
    H["putusan"] = dict(pakai=pakai, alasan=f"di luar sampel: jangka menengah {f_p(rb)} — rencana sekarang {f_p(rd)}")
    model = dict(versi=1, dibuat=H["dibuat"], dibuat_wib=H["dibuat_wib"], pakai=pakai, putusan=H["putusan"]["alasan"], batas_skor=cap,
                 keluar={s: (dict(KELUAR[j], idx=j, teks=teks(KELUAR[j])) if j is not None else None) for s, j in fin["pil"].items()},
                 uji={s: H["oos"]["per_strategi"][s]["menengah"] for s in INTI + TAMBAHAN})
    H["model"] = model

    def f_r(r):
        return f"{r['rata']:+.2f}% · menang {r['menang']}% ({r['n']})" if r and r.get("n") else "-"
    L = ["# 📈 Optimasi Beli Jangka Menengah", "",
         f"Dibuat {H['dibuat_wib']} · {len(B):,} sinyal beli (bukan meme) × {len(KELUAR)} cara keluar · cek: {H['cek']['sama']}% sinyal "
         "dengan rencana sekarang sama dengan uji model pasar · beli saja, gerbang model pasar", "",
         "## Putusan", "", f"**{'✅ DIPASANG ke radar' if pakai else '❌ Tidak dipasang'}.**", "",
         f"- Jangka menengah (walk-forward): {f_p(rb)}", f"- Rencana sekarang: {f_p(rd)}",
         f"- Beli & tahan BTC di periode yang sama: {btc['total']:+.1f}% · maks turun {btc['maxdd']:.1f}% · Sharpe {btc['sharpe']}",
         f"- Syarat (ditetapkan di muka): total > rencana sekarang dan maks turun tidak lebih buruk dari rencana sekarang − {BATAS_DD:.0f} poin.",
         f"- Berpasangan (100 urutan acak): jangka menengah lebih tinggi totalnya di {pas['total_lebih_baik']}, penurunan lebih kecil di {pas['maxdd_lebih_baik']}.", "",
         f"## Portofolio di luar sampel ({H['oos']['dari']} s/d akhir data, beli saja, maks 5 posisi, median 100 urutan acak)", "",
         "| Susunan | Total | Per tahun | Maks turun | Sharpe | Transaksi | Menang | Rata-rata |", "|---|---|---|---|---|---|---|---|"]
    for nm, r in H["oos"]["portofolio"].items():
        pt = " · ".join(f"{y}: {v:+.0f}%" for y, v in r["per_tahun"].items())
        L.append(f"| {nm} | **{r['total']:+.1f}%** ({r['total_min']:+.0f}…{r['total_maks']:+.0f}) | {pt} | {r['maxdd']:.1f}% | {r['sharpe']} | "
                 f"{r['transaksi']} dari {r['kandidat']} | {r['menang']}% | {r['rata']:+.2f}% |")
    pt = " · ".join(f"{y}: {v:+.0f}%" for y, v in btc["per_tahun"].items())
    L.append(f"| Beli & tahan BTC | {btc['total']:+.1f}% | {pt} | {btc['maxdd']:.1f}% | {btc['sharpe']} | 1 | - | - |")
    L += ["", "### Pilihan tiap tahun uji (hanya dari data sebelum tahun itu)", "", "| Tahun | " + " | ".join(NAMA[s] for s in INTI + TAMBAHAN) + " |",
          "|---|---|---|---|---|"]
    for th, w in H["walk"].items():
        L.append(f"| {th} | " + " | ".join(w["pilih"][s] or "tidak dipakai" for s in INTI + TAMBAHAN) + " |")
    L += ["", "### Per jenis sinyal di luar sampel", "", "| Jenis | Rencana sekarang | Jangka menengah | Lama pegang (hari) |", "|---|---|---|---|"]
    for s, x in H["oos"]["per_strategi"].items():
        L.append(f"| {NAMA[s]} | {f_r(x['sekarang'])} | {f_r(x['menengah'])} | {x['hari_sekarang'] or '-'} → {x['hari_menengah'] or '-'} |")
    L += ["", "### Maks posisi (hanya dilaporkan)", "", "| Maks posisi | Rencana sekarang | Jangka menengah |", "|---|---|---|"]
    L += [f"| {mk} | {f_p(x['sekarang'])} | {f_p(x['menengah'])} |" for mk, x in H["slot"].items()]
    top = sorted(H["tetap"].values(), key=lambda r: -r["total"])[:10]
    L += ["", "### Satu cara keluar untuk 🟢 & 🟩 sepanjang 2023 dst. — 10 teratas (MELIHAT KE BELAKANG, hanya penjelasan)", "",
          "| Cara keluar | Total | Maks turun | Sharpe | Menang |", "|---|---|---|---|---|"]
    L += [f"| {r['keluar']} | {r['total']:+.1f}% | {r['maxdd']:.1f}% | {r['sharpe']} | {r['menang']}% |" for r in top]
    r0 = H["tetap"][str(SEKARANG)]
    L += [f"| {r0['keluar']} (sekarang) | {r0['total']:+.1f}% | {r0['maxdd']:.1f}% | {r0['sharpe']} | {r0['menang']}% |", "",
          "## Model akhir (dilatih dari semua data; dipakai radar hanya bila putusan = dipasang)", ""]
    L += [f"- {NAMA[s]}: {model['keluar'][s]['teks'] if model['keluar'][s] else 'tidak dipakai'}" for s in INTI + TAMBAHAN]
    L += ["", "## Catatan jujur", "",
          "- Data latih (2020–2022) memuat bull run 2021 yang sangat besar; cara keluar yang menahan lama diuntungkan di sana.",
          "- Posisi yang belum selesai di akhir data ditutup di harga terakhir (bisa berubah).",
          "- Daftar koin = koin top CMC saat ini (yang sudah mati tidak ikut) — hasil beli cenderung terlalu bagus.",
          "- Aturan & syarat ditulis sebelum dijalankan. Statistik masa lalu, bukan jaminan. Bukan ajakan beli/jual."]
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "LAPORAN.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    json.dump(BT._json_safe(H), open(os.path.join(OUT, "hasil.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(BT._json_safe(model), open(os.path.join(OUT, "model.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    kv = pd.DataFrame(kurva)
    kv.index.name = "tanggal"
    kv.round(4).to_csv(os.path.join(OUT, "kurva.csv"))
    print("\n".join(L))
    print(f"selesai {time.time() - t0:.0f} dtk")
    return 0


def _lengkap(args):
    T, a, b = args
    r = BP.uji_portofolio(T, a, b)
    return dict(total=r["total"], maxdd=r["maxdd"], sharpe=r["sharpe"], menang=r["menang"], transaksi=r["transaksi"])


if __name__ == "__main__":
    sys.exit(tahap_model())
