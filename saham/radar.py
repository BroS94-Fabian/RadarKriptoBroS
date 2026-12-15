# -*- coding: utf-8 -*-
"""
RADAR HARIAN SAHAM AS (S&P 500) — dijalankan setelah bursa AS tutup.
  - pasar: SPY tren (MA50 & kemiringan, sama seperti filter BTC di kripto) + stage siklus SPY
  - peta siklus 4 stage seluruh S&P 500
  - kandidat hari ini: event beli siklus (awal Stage 2, tembus atap dasar, pullback ke Fibonacci) + status Graham
Sinyal dikirim ke Telegram HANYA bila uji saham_data/backtest/model.json lolos ("pakai": true).
Saat ini uji TIDAK lolos → kandidat hanya ditampilkan sebagai pantauan di halaman /saham/.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd

import siklus as SK
import strategi as ST

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "saham_data")
NAMA_EVENT = {"awal_stage2": "🟩 Awal Stage 2", "tembus_dasar": "🚀 Tembus atap dasar + volume",
              "pullback_fib": "↩️ Pullback Stage 2 ke Fibonacci"}


def _r(x, nd=4):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if not np.isfinite(x) else round(x, nd)


def muat_json(nama):
    try:
        with open(os.path.join(DATA, nama), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def jalankan(daftar: pd.DataFrame, H: dict, now: datetime) -> dict:
    model = muat_json(os.path.join("backtest", "model.json")) or {}
    uji = muat_json(os.path.join("backtest", "hasil.json"))
    graham = {r["ticker"]: r for r in (muat_json("graham.json") or {}).get("saham", [])}
    info = {r["ticker"]: r for r in daftar.to_dict("records")}
    spy = H.get("SPY")
    pasar = None
    if spy is not None and len(spy) > 220:
        c = spy["close"].to_numpy(float)
        rz = ST.rezim_pasar(c, price=float(c[-1]))
        sk = SK.analisa(*(spy[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume")), float(c[-1]))
        pasar = dict(harga=_r(c[-1], 2), tanggal=str(pd.Timestamp(spy["time"].iloc[-1]).date()), rezim=rz["rezim"],
                     teks=rz["teks"].replace("BTC", "SPY"), ma50=_r(rz.get("ma"), 2), stage=sk.get("stage"), stage_nama=sk.get("nama"),
                     fase=sk.get("teks"), chg1=_r((c[-1] / c[-2] - 1) * 100, 2), chg20=_r((c[-1] / c[-21] - 1) * 100, 2))
    R = model.get("rencana") or dict(tp1=8, sl=12, maks=60)
    SUS = {"awal_stage2": ["awal_stage2"], "tembus_dasar": ["tembus_dasar"], "pullback_fib": ["pullback_fib"],
           "stage2+tembus": ["awal_stage2", "tembus_dasar"], "semua_event": list(NAMA_EVENT)}
    dipakai = SUS.get((model.get("final") or {}).get("susunan"), [])
    jumlah, per_stage, kandidat = {str(k): 0 for k in range(5)}, {str(k): [] for k in range(1, 5)}, []
    tanggal = None
    for tk, d in H.items():
        if tk == "SPY" or len(d) < 260:
            continue
        o, h, l, c, v = (d[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
        F = SK.hitung(o, h, l, c, v)
        j = len(c) - 1
        st = int(F["stage"][j])
        jumlah[str(st)] += 1
        g = graham.get(tk) or {}
        if st:
            per_stage[str(st)].append(dict(ticker=tk, umur=int(F["umur"][j]), chg20=_r((c[j] / c[max(0, j - 20)] - 1) * 100, 1)))
        tanggal = max(tanggal or "", str(pd.Timestamp(d["time"].iloc[-1]).date()))
        ev = SK.event_beli(o, h, l, c, F, j)
        for nm, (tg, bt) in ev.items():
            kode, teks = SK.fase(F, j, float(c[j]))
            kandidat.append(dict(ticker=tk, nama=(info.get(tk) or {}).get("nama"), sektor=(info.get(tk) or {}).get("sektor"),
                                 event=nm, event_nama=NAMA_EVENT.get(nm, nm), terpakai=nm in dipakai,
                                 harga=_r(c[j], 2), chg1=_r((c[j] / c[j - 1] - 1) * 100, 2), stage=st, fase=teks,
                                 vol_rel=_r(F["vol_rel"][j], 2), target=_r(tg, 2), batal=_r(bt, 2),
                                 tp1=_r(c[j] * (1 + R["tp1"] / 100), 2), tp2=_r(c[j] * (1 + 2 * R["tp1"] / 100), 2),
                                 sl=_r(c[j] * (1 - R["sl"] / 100), 2),
                                 graham=g.get("status"), potensi=g.get("potensi"), pe=g.get("pe"),
                                 spark=[_r(x, 2) for x in c[-60:]]))
    urut_ev = {"awal_stage2": 0, "tembus_dasar": 1, "pullback_fib": 2}
    kandidat.sort(key=lambda k: (urut_ev.get(k["event"], 9), -(k["potensi"] if k["potensi"] is not None else -999)))
    for k in per_stage:
        per_stage[k].sort(key=lambda x: x["umur"])
    hasil = dict(dibuat=now.isoformat(timespec="seconds"), tanggal_data=tanggal, pasar=pasar, jumlah=jumlah,
                 baru=dict(stage2=[x["ticker"] for x in per_stage["2"] if x["umur"] <= 3],
                           stage4=[x["ticker"] for x in per_stage["4"] if x["umur"] <= 3]),
                 kandidat=kandidat, rencana=R, model=dict(pakai=bool(model.get("pakai")), putusan=model.get("putusan"),
                                                          teks=model.get("teks")),
                 uji=_ringkas_uji(uji))
    return hasil


def _ringkas_uji(U):
    if not U:
        return None
    kurva = []
    try:
        k = pd.read_csv(os.path.join(DATA, "backtest", "kurva.csv"), index_col=0)
        kurva = [[str(i)[:10]] + [_r(x, 4) for x in row] for i, row in zip(k.index, k.to_numpy())]
        seri = list(k.columns)
    except Exception:
        seri = []
    O = U["oos"]
    return dict(lolos=U["lolos"], syarat=U["syarat"], dari=O["dari"], sampai=O["sampai"], portofolio=O["portofolio"],
                spy=O["spy"], transaksi=O["transaksi"], rata=O["rata"], menang=O["menang"], t=O["t"],
                per_tahun=U["per_tahun"], kurva=kurva, seri=seri, data=U["data"])
