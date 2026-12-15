# -*- coding: utf-8 -*-
"""
RUMUS GRAHAM untuk saham S&P 500
    V = EPS × (8,5 + 2g) × 4,4 / Y
  EPS = laba per saham 12 bulan terakhir (diluted, Yahoo Finance)
  g   = pertumbuhan EPS per tahun (%), dari EPS tahunan 3–4 tahun terakhir, dibatasi 0–15% (konservatif).
        Bila tidak bisa dihitung (EPS lama minus/kosong) → 5%.
  4,4 = yield obligasi AAA saat Graham menulis rumusnya (1962)
  Y   = yield obligasi korporasi Aaa AS sekarang (Moody's, FRED DAAA)
Pembanding: V dengan g tetap 10% (seperti di video).
Status: potensi = V / harga − 1 → MURAH ≥ +25% · WAJAR −25%…+25% · MAHAL ≤ −25% · RUGI bila EPS ≤ 0.
"""
from __future__ import annotations

import math
from datetime import datetime

import numpy as np

G_MAKS, G_MIN, G_BAWAAN, G_VIDEO = 15.0, 0.0, 5.0, 10.0
BATAS = 25.0


def pertumbuhan(eps_tahunan: list) -> tuple[float | None, str]:
    """CAGR EPS dari tahun tertua ke terbaru (butuh ≥3 tahun data dan kedua ujung positif)."""
    if not eps_tahunan or len(eps_tahunan) < 3:
        return None, "data EPS tahunan kurang"
    (t0, e0), (t1, e1) = eps_tahunan[0], eps_tahunan[-1]
    if e0 <= 0 or e1 <= 0:
        return None, "EPS pernah minus"
    th = (datetime.fromisoformat(t1) - datetime.fromisoformat(t0)).days / 365.25
    if th < 1.5:
        return None, "rentang terlalu pendek"
    return (math.pow(e1 / e0, 1 / th) - 1) * 100, f"CAGR EPS {t0[:4]}–{t1[:4]}"


def nilai(eps: float, g: float, Y: float) -> float:
    return eps * (8.5 + 2 * g) * 4.4 / Y


def status(potensi: float | None, eps) -> str:
    if eps is None or not np.isfinite(eps) or eps <= 0:
        return "rugi"
    if potensi >= BATAS:
        return "murah"
    if potensi <= -BATAS:
        return "mahal"
    return "wajar"


def hitung(daftar, fund, Y: float, harga_akhir: dict | None = None) -> list[dict]:
    harga_akhir = harga_akhir or {}
    F = {r["ticker"]: r for r in fund.to_dict("records")}
    out = []
    for row in daftar.to_dict("records"):
        tk = row["ticker"]
        f = F.get(tk) or {}
        hrg = harga_akhir.get(tk) or f.get("harga")
        eps = f.get("eps")
        try:
            eps = float(eps) if eps is not None else None
            hrg = float(hrg) if hrg is not None else None
        except (TypeError, ValueError):
            eps = hrg = None
        if eps is not None and not np.isfinite(eps):
            eps = None
        g_raw, sumber_g = pertumbuhan(f.get("eps_tahunan") or [])
        if f.get("dasar_g", "EPS") != "EPS":
            sumber_g = sumber_g.replace("CAGR EPS", "CAGR laba bersih")
        g = G_BAWAAN if g_raw is None else float(np.clip(g_raw, G_MIN, G_MAKS))
        if g_raw is None:
            sumber_g = f"{sumber_g} → bawaan {G_BAWAAN:g}%"
        V = nilai(eps, g, Y) if eps is not None and eps > 0 else None
        V10 = nilai(eps, G_VIDEO, Y) if eps is not None and eps > 0 else None
        pot = (V / hrg - 1) * 100 if V and hrg else None
        pot10 = (V10 / hrg - 1) * 100 if V10 and hrg else None
        out.append(dict(ticker=tk, nama=row.get("nama"), sektor=row.get("sektor"), industri=row.get("industri"),
                        harga=_r(hrg), eps=_r(eps), g=round(g, 1), g_mentah=_r(g_raw, 3), g_sumber=sumber_g,
                        nilai=_r(V), potensi=_r(pot, 3), status=status(pot, eps),
                        nilai_g10=_r(V10), potensi_g10=_r(pot10, 3), status_g10=status(pot10, eps),
                        pe=_r(hrg / eps if eps and eps > 0 and hrg else None, 3), pe_wajar=round((8.5 + 2 * g) * 4.4 / Y, 1),
                        mcap=f.get("mcap"), riwayat=f.get("eps_tahunan") or [], dasar_g=f.get("dasar_g") or "EPS",
                        galat=f.get("galat")))
    out.sort(key=lambda r: (r["potensi"] is None, -(r["potensi"] or 0)))
    return out


def _r(x, sig: int = 4):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(x):
        return None
    if x == 0:
        return 0.0
    return round(x, max(0, sig - 1 - int(math.floor(math.log10(abs(x))))) if abs(x) < 10 ** sig else 0)


def ringkas(rows: list[dict]) -> dict:
    hit = {k: sum(1 for r in rows if r["status"] == k) for k in ("murah", "wajar", "mahal", "rugi")}
    hit10 = {k: sum(1 for r in rows if r["status_g10"] == k) for k in ("murah", "wajar", "mahal", "rugi")}
    ada = [r for r in rows if r["potensi"] is not None]
    pe = [r["pe"] for r in rows if r.get("pe")]
    per_sektor = {}
    for r in ada:
        s = per_sektor.setdefault(r["sektor"] or "-", dict(n=0, murah=0, pot=[]))
        s["n"] += 1
        s["murah"] += r["status"] == "murah"
        s["pot"].append(r["potensi"])
    per_sektor = {k: dict(n=v["n"], murah=v["murah"], median_potensi=round(float(np.median(v["pot"])), 1))
                  for k, v in sorted(per_sektor.items(), key=lambda kv: -float(np.median(kv[1]["pot"])))}
    return dict(jumlah=len(rows), dinilai=len(ada), status=hit, status_g10=hit10,
                median_potensi=round(float(np.median([r["potensi"] for r in ada])), 1) if ada else None,
                median_pe=round(float(np.median(pe)), 1) if pe else None, per_sektor=per_sektor)
