# -*- coding: utf-8 -*-
"""
Jalankan bagian saham AS.
  python -m saham.jalan --mode graham   → hitung rumus Graham untuk semua saham S&P 500 → saham_data/graham.json
  python -m saham.jalan --mode tes      → sama, tetapi hanya 8 saham (cek sumber data)
  python -m saham.jalan --mode harian   → Graham + radar harian (stage, kandidat) → saham_data/radar.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OUT = os.path.join(ROOT, "saham_data")
WIB = timezone(timedelta(hours=7))
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

from saham import data as SD          # noqa: E402
from saham import graham as G         # noqa: E402


def wib(d: datetime) -> str:
    d = d.astimezone(WIB)
    return f"{d.day} {BULAN[d.month - 1]} {d.year} {d:%H:%M} WIB"


def tulis_json(nama: str, obj) -> None:
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, nama), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False, default=str)


def mode_graham(tes: bool = False) -> dict:
    t0 = time.time()
    now = datetime.now(timezone.utc)
    daftar = SD.daftar_sp500()
    if tes:
        daftar = daftar[daftar["ticker"].isin(["AAPL", "MSFT", "NVDA", "BRK-B", "KO", "JPM", "XOM", "INTC"])]
    print(f"S&P 500: {len(daftar)} saham ({daftar['sumber'].iloc[0]})")
    os.makedirs(OUT, exist_ok=True)
    Y = SD.yield_aaa(cache=os.path.join(OUT, "yield_aaa.json"))
    print(f"Yield Aaa: {Y['nilai']}% ({Y['tanggal']})")
    fund = SD.fundamental(daftar["ticker"].tolist())
    gagal = fund[fund.get("galat").notna()] if "galat" in fund else fund.iloc[0:0]
    print(f"Fundamental: {len(fund) - len(gagal)} berhasil, {len(gagal)} gagal")
    rows = G.hitung(daftar, fund, Y["nilai"])
    if tes and "catatan_eps" in fund:
        for _, f in fund.iterrows():
            print(f"  {f['ticker']}: dasar={f.get('dasar_g')} riwayat={f.get('eps_tahunan')} catatan={str(f.get('catatan_eps'))[:120]}")
    rk = G.ringkas(rows)
    hasil = dict(dibuat=now.isoformat(timespec="seconds"), dibuat_wib=wib(now), yield_aaa=Y,
                 rumus="V = EPS × (8,5 + 2g) × 4,4 / Y", g=dict(maks=G.G_MAKS, min=G.G_MIN, bawaan=G.G_BAWAAN, video=G.G_VIDEO),
                 batas_persen=G.BATAS, sumber_daftar=daftar["sumber"].iloc[0], gagal=len(gagal),
                 ringkas=rk, saham=rows, durasi_detik=round(time.time() - t0))
    if not tes:
        tulis_json("graham.json", hasil)
        laporan_graham(hasil)
    print(json.dumps(rk, ensure_ascii=False)[:1500])
    for r in rows[:15]:
        print(f"  {r['ticker']:6} harga {r['harga']} eps {r['eps']} g {r['g']} → V {r['nilai']} ({r['potensi']}%) {r['status']}")
    return hasil


def _p(x, nd=1):
    if x is None:
        return "-"
    s = f"{abs(x):,.{nd}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return ("+" if x > 0 else "−" if x < 0 else "") + s


def laporan_graham(H: dict) -> None:
    rk, rows = H["ringkas"], H["saham"]
    Y = H["yield_aaa"]
    L = [f"# Rumus Graham untuk S&P 500 — {H['dibuat_wib']}", "",
         f"`{H['rumus']}` · Y = {Y['nilai']}% ({Y['sumber']}, {Y['tanggal']}) · g = pertumbuhan EPS 3–4 tahun, "
         f"dibatasi {H['g']['min']:g}–{H['g']['maks']:g}% (bawaan {H['g']['bawaan']:g}% bila tidak bisa dihitung).", "",
         f"Dinilai {rk['dinilai']} dari {rk['jumlah']} saham · median P/E {rk['median_pe']} · median potensi {_p(rk['median_potensi'])}%.", "",
         "| Status | g dari riwayat EPS | g tetap 10% (seperti video) |", "|---|---|---|"]
    for k, nm in (("murah", "🟢 Murah (potensi ≥ +25%)"), ("wajar", "🟡 Wajar"), ("mahal", "🔴 Mahal (≤ −25%)"),
                  ("rugi", "⚪ Rugi / EPS ≤ 0")):
        L.append(f"| {nm} | {rk['status'][k]} | {rk['status_g10'][k]} |")
    L += ["", "## 25 saham dengan potensi terbesar", "", "| Saham | Sektor | Harga | EPS | g | Nilai Graham | Potensi |",
          "|---|---|---|---|---|---|---|"]
    for r in [x for x in rows if x["potensi"] is not None][:25]:
        L.append(f"| {r['ticker']} {r['nama']} | {r['sektor']} | ${r['harga']} | {r['eps']} | {r['g']}% | ${r['nilai']} | {_p(r['potensi'])}% |")
    L += ["", "## Per sektor (median potensi)", "", "| Sektor | Saham | Murah | Median potensi |", "|---|---|---|---|"]
    for s, v in rk["per_sektor"].items():
        L.append(f"| {s} | {v['n']} | {v['murah']} | {_p(v['median_potensi'])}% |")
    L += ["", "Catatan: rumus Graham dibuat untuk perusahaan stabil. Bank, asuransi, REIT, saham siklikal dan perusahaan yang "
          "labanya sedang di puncak/dasar siklus sering terlihat murah/mahal palsu. Ini penyaring awal, bukan rekomendasi."]
    with open(os.path.join(OUT, "LAPORAN_GRAHAM.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def mode_radar() -> dict:
    from saham import radar as RD
    now = datetime.now(timezone.utc)
    daftar = SD.daftar_sp500()
    mulai = (now - timedelta(days=560)).date().isoformat()
    H = SD.harga(daftar["ticker"].tolist() + ["SPY"], mulai=mulai)
    print(f"Harga: {len(H)} saham sejak {mulai}")
    hasil = RD.jalankan(daftar, H, now)
    hasil["dibuat_wib"] = wib(now)
    tulis_json("radar.json", hasil)
    p = hasil["pasar"] or {}
    print(f"SPY {p.get('harga')} · {p.get('rezim')} · {p.get('stage_nama')} · peta {hasil['jumlah']} · kandidat {len(hasil['kandidat'])}")
    for k in hasil["kandidat"][:20]:
        print(f"  {k['ticker']:6} {k['event']:13} ${k['harga']} graham {k['graham']} {k['potensi']}")
    return hasil


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="graham", choices=["graham", "tes", "harian", "radar"])
    a = ap.parse_args()
    if a.mode in ("graham", "tes", "harian"):
        try:
            mode_graham(tes=a.mode == "tes")
        except Exception as ex:
            if a.mode != "harian":
                raise
            print(f"  ! Graham gagal ({ex}) — radar tetap jalan dengan data Graham sebelumnya")
    if a.mode in ("harian", "radar"):
        mode_radar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
