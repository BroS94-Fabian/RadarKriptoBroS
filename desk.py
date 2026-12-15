# -*- coding: utf-8 -*-
"""
AGENT DESK
==========
Menyusun data tab "🤖 Agent Desk" di dashboard dari hasil satu putaran radar:
  - 10 agen (bagian radar yang sudah ada) + 1 otak (model kondisi pasar) beserta status terbarunya
  - koin fokus (sinyal terbaru → koin pantauan → kandidat terkuat) + 5 kandidat lain
  - posisi terbuka dari rekam jejak sinyal
  - SALDO SIMULASI: mulai $100, mengikuti SEMUA sinyal yang benar-benar dikirim radar
    (modal dibagi rata, maks N posisi bersamaan, sudah termasuk biaya & pajak) → angka asli, termasuk saat minus
  - saldo uji ulang 2023–sekarang (model yang sedang dipakai, dari model_pasar/)
  - live feed: sinyal dikirim, ditahan (+ alasan), TP1/TP2/SL, koin pantauan, posisi dilewati karena slot penuh

Status yang perlu diingat antar putaran disimpan di state["desk"].
Simulasi ≠ uang sungguhan, ≠ jaminan hasil.
"""
from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timedelta, timezone

import pasar as PS

ROOT = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(ROOT, "model_pasar")
WIB = timezone(timedelta(hours=7))
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]

MODAL_AWAL = 100.0
FEED_MAKS = 80
FEED_HARI = 14
KURVA_MAKS = 1500
SELESAI = ("kena TP1", "kena TP2", "kena SL", "impas setelah TP1", "batas waktu")
JENIS = {  # (jenis rekam jejak, kelas) → label
    ("radar", "naik"): ("🟢", "Beli"), ("radar", "turun"): ("🔴", "Potensi turun"),
    ("stage2", "naik"): ("🟩", "Beli · awal Stage 2"), ("short", "turun"): ("🔻", "Jual dulu"),
}
HASIL = {"kena TP1": "ambil untung (TP1)", "kena TP2": "ambil untung (TP2)", "kena SL": "kena stop loss",
         "impas setelah TP1": "impas setelah TP1", "batas waktu": "batas waktu 30 hari"}


# --------------------------------------------------------------------------- #
# util
# --------------------------------------------------------------------------- #
def _dt(s: str) -> datetime:
    d = datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def wib(ts: str | datetime, hari: bool = False) -> str:
    d = (_dt(ts) if isinstance(ts, str) else ts).astimezone(WIB)
    s = f"{d.day} {BULAN[d.month - 1]} {d:%H:%M}"
    return f"{HARI[d.weekday()]}, {s}" if hari else s


def _r(x, nd: int = 6):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    if x != x:
        return None
    if x == 0:
        return 0.0
    from math import floor, log10
    return round(x, max(0, nd - 1 - int(floor(log10(abs(x))))))


def _f(x, nd: int = 2):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if x != x else round(x, nd)


def maks_posisi(cfg: dict) -> int:
    p = float(cfg.get("maks_posisi_persen", 20) or 20)
    return max(1, int(round(100 / p)))


def _usd(x: float, tanda: bool = False) -> str:
    t = f"{abs(x):,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return ("−" if x < 0 else ("+" if tanda and x > 0 else "")) + "$" + t


def _pc(x: float, nd: int = 1) -> str:
    t = f"{abs(x):.{nd}f}".replace(".", ",")
    return ("−" if x < 0 else "+" if x > 0 else "") + t + "%"


def _waktu_tutup(e: dict, nowi: str) -> str:
    if e.get("ts_rencana"):
        return e["ts_rencana"]
    cand = [e.get("ts_update") or nowi]
    if e.get("ts_hasil") and e.get("hasil") in ("kena batal", "kena target"):
        cand.append(e["ts_hasil"])
    return min(cand, key=lambda t: _dt(t))


def _label(e: dict) -> tuple[str, str]:
    return JENIS.get((e.get("jenis", "radar"), e.get("kelas")), ("•", "Sinyal"))


def _tutup(e: dict) -> bool:
    return e.get("hasil_rencana") in SELESAI


# --------------------------------------------------------------------------- #
# Saldo simulasi (buku) + feed
# --------------------------------------------------------------------------- #
def _feed(D: dict, ts: str, jenis: str, ikon: str, judul: str, detail: str = "", nilai: str = "", nada: str = ""):
    D["feed"].append(dict(ts=ts, jenis=jenis, ikon=ikon, judul=judul, detail=detail, nilai=nilai, nada=nada))


def _ekuitas(B: dict) -> float:
    return B["kas"] + sum(p["modal"] * (1 + (p.get("pnl") or 0.0) / 100) for p in B["buka"].values())


def _titik(B: dict, ts: str, paksa: bool = False) -> None:
    eq = round(_ekuitas(B), 2)
    K = B["kurva"]
    if K and not paksa:
        last_ts, last_eq = K[-1]
        if (_dt(ts) - _dt(last_ts)).total_seconds() < 50 * 60 and abs(last_eq - eq) < 0.005:
            return
    K.append([ts, eq])
    if len(K) > KURVA_MAKS:   # tipiskan separuh awal (simpan tiap titik ke-4)
        h = len(K) // 2
        B["kurva"] = K[:h][::4] + K[h:]


def perbarui_buku(D: dict, riw: list, now: datetime, cfg: dict) -> list[str]:
    """Putar ulang rekam jejak ke saldo simulasi. Mengembalikan id sinyal yang baru dibuka/ditutup putaran ini."""
    nowi = now.isoformat(timespec="seconds")
    maks = maks_posisi(cfg)
    B = D.get("buku")
    if not B:
        mulai = min([e["ts"] for e in riw], default=nowi)
        B = D["buku"] = dict(mulai=mulai, kas=MODAL_AWAL, buka={}, tutup=[], lewati=[], kurva=[[mulai, MODAL_AWAL]])
    sudah = set(B["buka"]) | {t["id"] for t in B["tutup"]} | set(B["lewati"])
    peta = {e["id"]: e for e in riw}
    kejadian = []   # (waktu, urutan, aksi, entri)
    for e in riw:
        if e["id"] not in sudah:
            kejadian.append((e["ts"], 0, "buka", e))
            if _tutup(e):
                kejadian.append((_waktu_tutup(e, nowi), 1, "tutup", e))
    for i, p in list(B["buka"].items()):
        e = peta.get(i)
        if e is None:    # catatan sudah dihapus dari rekam jejak → tutup dengan nilai terakhir
            kejadian.append((nowi, 1, "hilang", dict(id=i, **p)))
        elif _tutup(e):
            kejadian.append((_waktu_tutup(e, nowi), 1, "tutup", e))
    berubah = []
    for ts, _, aksi, e in sorted(kejadian, key=lambda k: (k[0], k[1])):
        ikon, nama = _label(e) if aksi != "hilang" else ("•", "Posisi")
        if aksi == "buka":
            if len(B["buka"]) >= maks:
                B["lewati"].append(e["id"])
                _feed(D, ts, "lewati", "⏭", f"Dilewati {e['base']}", f"{nama} · slot penuh (maks {maks} posisi)",
                      "", "muted")
                continue
            modal = round(min(B["kas"], _ekuitas(B) / maks), 2)
            if modal <= 0:
                B["lewati"].append(e["id"])
                continue
            B["kas"] = round(B["kas"] - modal, 4)
            rc = e.get("rencana") or {}
            B["buka"][e["id"]] = dict(base=e["base"], symbol=e["symbol"], jenis=e.get("jenis", "radar"),
                                      kelas=e["kelas"], ts=e["ts"], modal=modal, pnl=0.0, tp1=False)
            det = []
            if rc.get("tp1_pct") is not None:
                det.append(f"TP1 {_pc(rc['tp1_pct'], 0)}")
            if rc.get("sl_pct") is not None:
                det.append(f"SL {_pc(-abs(rc['sl_pct']) if e['kelas'] == 'naik' else abs(rc['sl_pct']), 0)}")
            _feed(D, ts, "buka", ikon, f"{nama} {e['base']}", " · ".join(det), _usd(modal), "good")
            berubah.append(e["id"])
        else:
            p = B["buka"].pop(e["id"], None)
            if p is None:
                continue
            pnl = float(e.get("pnl_rencana_bersih") if aksi == "tutup" and e.get("pnl_rencana_bersih") is not None
                        else p.get("pnl") or 0.0)
            hasil = e.get("hasil_rencana") if aksi == "tutup" else "tidak terpantau lagi"
            usd = round(p["modal"] * pnl / 100, 2)
            B["kas"] = round(B["kas"] + p["modal"] + usd, 4)
            B["tutup"].append(dict(id=e["id"], base=p["base"], jenis=p["jenis"], kelas=p["kelas"], ts=p["ts"],
                                   ts_tutup=ts, pnl=_f(pnl), usd=usd, hasil=hasil))
            _feed(D, ts, "tutup", "✅" if usd > 0 else ("➖" if usd == 0 else "⛔"), f"Tutup {p['base']}",
                  f"{HASIL.get(hasil, hasil)} · {_pc(pnl)}", _usd(usd, tanda=True),
                  "good" if usd > 0 else ("crit" if usd < 0 else "muted"))
            berubah.append(e["id"])
        _titik(B, ts, paksa=True)
    # posisi yang masih berjalan: nilai sekarang + TP1 baru tersentuh
    for i, p in B["buka"].items():
        e = peta.get(i)
        if not e:
            continue
        if e.get("pnl_rencana_bersih") is not None:
            p["pnl"] = float(e["pnl_rencana_bersih"])
        if e.get("tp1_kena") and not p.get("tp1"):
            p["tp1"] = True
            _feed(D, nowi, "tp1", "🎯", f"TP1 {p['base']}", "jual 50% · stop loss pindah ke harga beli", "", "good")
            berubah.append(i)
    B["tutup"] = B["tutup"][-300:]
    B["lewati"] = B["lewati"][-300:]
    _titik(B, nowi)
    return berubah


def catat_tahan(D: dict, results: list, stage2: list, shorts: list, now: datetime, cfg: dict | None = None) -> list[dict]:
    """Sinyal yang ditahan filter: masuk feed sekali per koin + jenis per hari.
    Bila banyak sekaligus (pasar lemah), digabung jadi satu baris per alasan supaya feed tidak banjir."""
    cfg = cfg or {}
    hari = now.astimezone(WIB).date().isoformat()
    tahan = D.setdefault("tahan", {})
    nowi = now.isoformat(timespec="seconds")
    kelas_radar = ("naik", "turun") if cfg.get("kirim_alert_turun") else ("naik",)
    calon = [(r, "radar", r.get("ditahan")) for r in results
             if r.get("ditahan") and r.get("kelas_asli") in kelas_radar]
    calon += [(r, "stage2", r["stage2"]["ditahan"]) for r in stage2 if r["stage2"].get("ditahan")]
    calon += [(r, "short", r["short"]["ditahan"]) for r in shorts if r["short"].get("ditahan")]
    out, baru = [], {}
    for r, jenis, alasan in calon:
        kelas = "turun" if jenis == "short" else (r.get("kelas_asli") if jenis == "radar" else "naik")
        ikon, nama = JENIS.get((jenis, kelas), ("•", "Sinyal"))
        teks = str(alasan).replace("ditahan: ", "")
        out.append(dict(base=r["base"], symbol=r["symbol"], jenis=jenis, nama=nama, alasan=teks))
        key = f"{r['symbol']}|{jenis}|{hari}"
        if key in tahan:
            continue
        tahan[key] = hari
        baru.setdefault((nama, teks), []).append(r["base"])
    for (nama, teks), bases in baru.items():
        if len(bases) <= 2:
            for b in bases:
                _feed(D, nowi, "tahan", "⏸", f"Ditahan {b}", f"{nama} · {teks}", "dilewati", "crit")
        else:
            daftar = ", ".join(bases[:6]) + ("…" if len(bases) > 6 else "")
            _feed(D, nowi, "tahan", "⏸", f"Ditahan {len(bases)} sinyal", f"{nama} · {teks} · {daftar}", "dilewati", "crit")
    batas = (now.astimezone(WIB).date() - timedelta(days=3)).isoformat()
    D["tahan"] = {k: v for k, v in tahan.items() if v >= batas}
    return out


# --------------------------------------------------------------------------- #
# Saldo uji ulang (model yang dipakai)
# --------------------------------------------------------------------------- #
def uji_ulang() -> dict | None:
    try:
        with open(os.path.join(MODEL_DIR, "hasil.json"), encoding="utf-8") as f:
            H = json.load(f)
        versi = (H.get("putusan") or {}).get("versi")
        port = ((H.get("oos") or {}).get("portofolio") or {})
        if not versi or versi not in port:
            return None
        with open(os.path.join(MODEL_DIR, "kurva.csv"), encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        if not rows or versi not in rows[0]:
            return None
        titik, last_wk = [], None
        for i, row in enumerate(rows):
            tg = row["tanggal"]
            wk = datetime.fromisoformat(tg).isocalendar()[:2]
            if wk != last_wk or i == len(rows) - 1:
                titik.append([tg, round(float(row[versi]) * MODAL_AWAL, 2)])
                last_wk = wk
        st = port[versi]
        return dict(versi=versi, dari=(H.get("oos") or {}).get("dari"), sampai=(H.get("oos") or {}).get("sampai"),
                    kurva=titik, total=st.get("total"), maxdd=st.get("maxdd"), sharpe=st.get("sharpe"),
                    cagr=st.get("cagr"), transaksi=st.get("transaksi"), menang=st.get("menang"),
                    per_tahun=st.get("per_tahun"), maks_posisi=H.get("maks_posisi"))
    except Exception as ex:   # file belum ada / format berubah → bagian ini disembunyikan
        print(f"  ! agent desk: uji ulang tidak terbaca ({ex})")
        return None


# --------------------------------------------------------------------------- #
# Agen, fokus, kandidat
# --------------------------------------------------------------------------- #
def _num(x, nd=1) -> str:
    s = f"{abs(x):,.{nd}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return ("−" if x < 0 else "") + s


def _spark(r: dict, n: int = 30) -> list:
    g = r.get("_g") or {}
    dc = g.get("dc")
    if dc is None or not len(dc):
        return []
    return [_r(x, 5) for x in dc["close"].to_numpy(dtype=float)[-n:]]


def _candle(r: dict, n: int = 48) -> list:
    g = r.get("_g") or {}
    dc = g.get("dc")
    if dc is None or not len(dc):
        return []
    d = dc.tail(n)
    return [[str(t)[:10], _r(o, 6), _r(h, 6), _r(lo, 6), _r(c, 6)]
            for t, o, h, lo, c in zip(d["time"], d["open"], d["high"], d["low"], d["close"])]


def otak(rz: dict, kp: dict | None, model: dict | None, pakai_model: bool, cfg: dict) -> dict:
    rez = rz.get("rezim", "netral")
    fp = str(cfg.get("filter_pasar", True)).lower()
    beli_ok = rez == "naik" if fp == "ketat" else rez != "turun"
    jual_ok = rez != "naik"
    why_b = None if beli_ok else f"BTC {'tren turun' if rez == 'turun' else 'sideways'}"
    why_j = None if jual_ok else "BTC tren naik"
    if pakai_model and kp:
        if beli_ok:
            ok, w = PS.izin(model, "radar_naik", kp)
            beli_ok, why_b = ok, (None if ok else w)
        if jual_ok:
            ok, w = PS.izin(model, "pantul_fib", kp)
            jual_ok, why_j = ok, (None if ok else w)
    if beli_ok and jual_ok:
        status = "beli & jual dulu diizinkan"
    elif beli_ok:
        status = "beli diizinkan"
    elif jual_ok:
        status = "beli ditahan · jual dulu diizinkan"
    else:
        status = "semua sinyal ditahan"
    return dict(status=status, beli=beli_ok, jual=jual_ok, alasan_beli=why_b, alasan_jual=why_j,
                rezim=rez, btc=_r(rz.get("harga")), btc_teks=rz.get("teks"),
                skor=(kp or {}).get("skor"), nama=(kp or {}).get("nama"), ikon=(kp or {}).get("ikon"),
                model=bool(pakai_model))


def agen(results, cfg, ps, stage2, shorts, kand_short, tahan, D, riw, now, src_rank) -> list[dict]:
    A = []
    nowi = now
    hari = now.astimezone(WIB).date()
    n = len(results)
    top_n = int(cfg.get("top_n", 200))
    # 1 pemindai
    gerak = sorted([r for r in results if r.get("chg24") is not None], key=lambda r: -abs(r["chg24"]))
    g0 = gerak[0] if gerak else None
    A.append(dict(id="pindai", nama="Pemindai", ikon="📡", peran="masuk",
                  teks=f"{n} koin · top {top_n}", level=max(1, min(5, round(5 * n / max(1, top_n)))),
                  aktif=True, chip=f"{g0['base']} {'+' if g0['chg24'] > 0 else ''}{_num(g0['chg24'])}% 24j" if g0 else None,
                  koin=g0["base"] if g0 else None))
    # 2 lonjakan volume
    vol = [(r, (r.get("akumulasi") or {}).get("rvol_h") or 0, (r.get("akumulasi") or {}).get("rvol_d") or 0)
           for r in results]
    vh = max(vol, key=lambda x: x[1], default=None)
    vd = max(vol, key=lambda x: x[2], default=None)
    if vh and vh[1] >= 3:
        teks, chip, lv, koin = f"{vh[0]['base']} vol 1 jam {_num(vh[1])}×", f"{vh[0]['base']} vol {_num(vh[1])}×", \
            min(5, 2 + int(vh[1] // 2)), vh[0]["base"]
    elif vd and vd[2] >= 1.5:
        teks, chip, lv, koin = f"{vd[0]['base']} vol 24 jam {_num(vd[2])}×", f"{vd[0]['base']} vol {_num(vd[2])}×", \
            min(5, 1 + int(vd[2])), vd[0]["base"]
    else:
        teks, chip, lv, koin = "volume normal di semua koin", None, 1, None
    A.append(dict(id="volume", nama="Volume", ikon="📊", peran="masuk", teks=teks, level=lv,
                  aktif=chip is not None, chip=chip, koin=koin))
    # 3 pelacak whale (akumulasi vs distribusi)
    def ak(r):
        a = r.get("akumulasi") or {}
        return a.get("obv_trend"), a.get("cmf")
    akum = [r for r in results if (ak(r)[0] or 0) >= 0.3 and (ak(r)[1] or 0) >= 0.05]
    dist = [r for r in results if (ak(r)[0] or 0) <= -0.3 and (ak(r)[1] or 0) <= -0.05]
    akum.sort(key=lambda r: -(ak(r)[1] or 0))
    A.append(dict(id="whale", nama="Pelacak whale", ikon="🐋", peran="masuk",
                  teks=f"{len(akum)} dikumpulkan · {len(dist)} dilepas",
                  level=min(5, 1 + len(akum) // 4), aktif=bool(akum),
                  chip=f"{akum[0]['base']} akumulasi" if akum else None, koin=akum[0]["base"] if akum else None))
    # 4 siklus 4 stage
    j = (ps or {}).get("jumlah") or {}
    tot = max(1, sum(int(j.get(k, 0)) for k in ("1", "2", "3", "4")))
    td = (ps or {}).get("tembus_dasar") or []
    A.append(dict(id="siklus", nama="Siklus 4 stage", ikon="🔄", peran="masuk",
                  teks=f"🟩 {j.get('2', 0)} naik · 🟥 {j.get('4', 0)} turun",
                  level=max(1, min(5, round(5 * int(j.get("2", 0)) / tot) + 1)), aktif=bool(td),
                  chip=f"{td[0]} tembus dasar" if td else None, koin=td[0] if td else None))
    # 5 pengatur waktu masuk
    s2 = [r for r in stage2]
    sh = [r for r in shorts]
    if s2 or sh:
        lolos = [r for r in s2 if not r["stage2"].get("ditahan")] + [r for r in sh if not r["short"].get("ditahan")]
        bag = ([f"{len(s2)} awal Stage 2"] if s2 else []) + ([f"{len(sh)} pantulan Stage 4"] if sh else [])
        if len(lolos) < len(s2) + len(sh):
            bag.append(f"{len(s2) + len(sh) - len(lolos)} ditahan")
        x = (lolos or (s2 + sh))[0]
        teks, chip, koin = " · ".join(bag), (f"masuk {x['base']}" if lolos else f"{x['base']} ditahan"), x["base"]
    elif kand_short:
        teks, chip, koin = f"{len(kand_short)} kandidat jual dulu (tunggu candle merah)", \
            f"tunggu {kand_short[0]['base']}", kand_short[0]["base"]
    else:
        teks, chip, koin = "menunggu setup masuk", None, None
    A.append(dict(id="masuk", nama="Waktu masuk", ikon="⏱️", peran="masuk", teks=teks,
                  level=min(5, 1 + len(s2) + len(sh) + len(kand_short) // 3), aktif=chip is not None,
                  chip=chip, koin=koin))
    # 6 perisai meme
    meme = [r for r in results if r.get("meme")]
    blok = [t for t in tahan if "meme" in t["alasan"]]
    fm = str(cfg.get("filter_meme", "ketat")).lower()
    A.append(dict(id="perisai", nama="Perisai meme", ikon="🛡️", peran="risiko",
                  teks=f"{len(meme)} meme diabaikan" if fm == "abaikan" else f"{len(meme)} meme · mode {fm}", level=5 if fm == "abaikan" else 3,
                  aktif=bool(blok), chip=f"blokir {blok[0]['base']}" if blok else None,
                  koin=blok[0]["base"] if blok else None))
    # 7 pengatur ukuran
    B = D.get("buku") or {}
    mp = maks_posisi(cfg)
    nb = len(B.get("buka") or {})
    modal = float(cfg.get("modal_rp", 0) or 0)
    pp = float(cfg.get("maks_posisi_persen", 20) or 20)
    teks = (f"Rp{modal * pp / 100:,.0f}".replace(",", ".") + f" per posisi · maks {mp}") if modal > 0 \
        else f"{pp:g}% modal per posisi · maks {mp}"
    A.append(dict(id="ukuran", nama="Ukuran posisi", ikon="⚖️", peran="risiko", teks=teks,
                  level=max(1, round(5 * nb / mp)), aktif=False, chip=None, koin=None))
    # 8 pengirim sinyal (Telegram)
    hari_ini = [e for e in riw if _dt(e["ts"]).astimezone(WIB).date() == hari]
    baru = [e for e in riw if (nowi - _dt(e["ts"])).total_seconds() < 50 * 60]
    A.append(dict(id="kirim", nama="Kirim sinyal", ikon="📨", peran="keluar",
                  teks=(f"{len(hari_ini)} sinyal terkirim hari ini" if hari_ini else "0 sinyal hari ini"),
                  level=min(5, len(hari_ini)) or 1, aktif=bool(baru),
                  chip=f"kirim {baru[-1]['base']}" if baru else None, koin=baru[-1]["base"] if baru else None))
    # 9 take profit & 10 stop guard
    nb_list = list((B.get("buka") or {}).values())
    tp_baru = [f for f in D.get("feed", []) if f["jenis"] in ("tp1", "tutup") and f.get("nada") == "good"
               and (now - _dt(f["ts"])).total_seconds() < 50 * 60]
    sl_baru = [f for f in D.get("feed", []) if f["jenis"] == "tutup" and f.get("nada") == "crit"
               and (now - _dt(f["ts"])).total_seconds() < 50 * 60]
    A.append(dict(id="tp", nama="Take profit", ikon="🎯", peran="keluar",
                  teks=f"mengawasi {len(nb_list)} target" if nb_list else "belum ada posisi",
                  level=max(1, min(5, len(nb_list))), aktif=bool(tp_baru),
                  chip=tp_baru[-1]["judul"] if tp_baru else None, koin=None))
    A.append(dict(id="sl", nama="Stop guard", ikon="🔒", peran="keluar",
                  teks=f"menjaga {len(nb_list)} stop" if nb_list else "belum ada posisi",
                  level=max(1, min(5, len(nb_list))), aktif=bool(sl_baru),
                  chip=sl_baru[-1]["judul"] if sl_baru else None, koin=None))
    return A


def _ck(ck: dict | None) -> dict | None:
    if not ck:
        return None
    return dict(cocok=ck.get("cocok"), butir=[dict(nama=b["nama"], nilai=b["nilai"]) for b in ck.get("butir", [])])


def fokus_dan_kandidat(results, riw, pilihan, stage2, shorts, kand_short, tahan, O, now) -> tuple[dict | None, list]:
    by = {r["symbol"]: r for r in results}
    urut = []   # (symbol, alasan, arah)

    def tambah(sym, alasan, arah):
        if sym in by and sym not in [u[0] for u in urut]:
            urut.append((sym, alasan, arah))
    for e in sorted(riw, key=lambda e: e["ts"], reverse=True):
        if e.get("hasil_rencana") == "berjalan":
            tambah(e["symbol"], "posisi berjalan", e["kelas"])
    if pilihan and pilihan.get("symbol"):
        tambah(pilihan["symbol"], "koin pantauan hari ini", "turun" if pilihan.get("sisi") == "short" else "naik")
    for r in stage2 + shorts:
        tambah(r["symbol"], "awal Stage 2" if r in stage2 else "pantulan Stage 4", "naik" if r in stage2 else "turun")
    for r in kand_short:
        tambah(r["symbol"], "kandidat jual dulu", "turun")
    for t in tahan:
        tambah(t["symbol"], f"ditahan: {t['alasan']}", "turun" if t["jenis"] == "short" else "naik")
    for r in sorted(results, key=lambda r: -max(r["skor_naik"], r["skor_turun"])):
        tambah(r["symbol"], "skor radar tertinggi", "naik" if r["skor_naik"] >= r["skor_turun"] else "turun")
        if len(urut) >= 6:
            break
    if not urut:
        return None, []
    pos = {e["symbol"]: e for e in riw if e.get("hasil_rencana") == "berjalan"}

    def ringkas(sym, alasan, arah):
        r = by[sym]
        sk = r.get("siklus") or {}
        ck = r.get("checklist_short") if arah == "turun" and r.get("checklist_short") else r.get("checklist")
        cki = _ck(ck)
        skor = r["skor_naik"] if arah == "naik" else r["skor_turun"]
        izin = O["beli"] if arah == "naik" else O["jual"]
        if sym in pos:
            keputusan = "POSISI BERJALAN"
        elif r["kelas"] in ("naik", "turun") or (r.get("stage2") and not r["stage2"].get("ditahan")) \
                or (r.get("short") and not r["short"].get("ditahan")):
            keputusan = "SINYAL"
        elif not izin:
            keputusan = "TAHAN"
        else:
            keputusan = "PANTAU"
        e = pos.get(sym)
        return dict(symbol=sym, base=r["base"], alasan=alasan, arah=arah, harga=r["price"], chg24=r.get("chg24"),
                    chg7=r.get("chg7"), skor=skor, stage=sk.get("stage"), stage_nama=sk.get("nama"),
                    fase_teks=sk.get("teks"), checklist=cki, keputusan=keputusan, spark=_spark(r),
                    pnl=e.get("pnl_rencana_bersih") if e else None)
    fs, fa, fr = urut[0]
    F = ringkas(fs, fa, fr)
    r = by[fs]
    F["candle"] = _candle(r)
    F["meme"] = bool(r.get("meme"))
    sk = r.get("siklus") or {}
    zona = sk.get("short_kandidat") or sk.get("short_fib")
    F["zona"] = dict(atas=zona.get("f618"), bawah=zona.get("f382")) if zona and fr == "turun" else None
    e = pos.get(fs)
    F["rencana"] = e.get("rencana") if e else (r.get("rencana") if r["kelas"] in ("naik", "turun") else None)
    # baris "terminal" otak
    ck = F["checklist"]
    bag = [f"{F['stage_nama'] or 'stage ?'}"]
    if ck:
        bag.append(f"checklist {ck['cocok']}/6")
    bag.append(f"skor {'beli' if fr == 'naik' else 'jual'} {F['skor']}")
    if F["meme"]:
        bag.append("meme")
    alasan_izin = O["alasan_beli"] if fr == "naik" else O["alasan_jual"]
    bag.append(f"{'pasar mengizinkan' if (O['beli'] if fr == 'naik' else O['jual']) else 'pasar: ' + (alasan_izin or 'tidak diizinkan')}")
    F["terminal"] = " · ".join(bag) + f" → {F['keputusan']}"
    K = [ringkas(*u) for u in urut[1:6]]
    return F, K


def posisi_terbuka(riw: list, D: dict, cfg: dict) -> dict:
    B = D.get("buku") or {}
    out = []
    for i, p in (B.get("buka") or {}).items():
        e = next((x for x in riw if x["id"] == i), None)
        if not e:
            continue
        rc = e.get("rencana") or {}
        out.append(dict(base=e["base"], symbol=e["symbol"], jenis=e.get("jenis", "radar"), kelas=e["kelas"],
                        label=_label(e)[1], ikon=_label(e)[0], ts=e["ts"], wib=wib(e["ts"]), entry=e["harga"],
                        now=e.get("harga_now"), pnl=e.get("pnl_rencana_bersih"), modal=p["modal"],
                        nilai=round(p["modal"] * (1 + (p.get("pnl") or 0) / 100), 2), tp1=rc.get("tp1"),
                        tp2=rc.get("tp2"), sl=rc.get("sl"), tp1_pct=rc.get("tp1_pct"), tp2_pct=rc.get("tp2_pct"),
                        sl_pct=rc.get("sl_pct"), tp1_kena=bool(e.get("tp1_kena")),
                        jam=round((datetime.now(timezone.utc) - _dt(e["ts"])).total_seconds() / 3600, 1)))
    out.sort(key=lambda x: x["ts"], reverse=True)
    return dict(maks=maks_posisi(cfg), daftar=out)


def saldo_live(D: dict) -> dict:
    B = D.get("buku") or {}
    T = B.get("tutup") or []
    eq = round(_ekuitas(B), 2) if B else MODAL_AWAL
    menang = sum(1 for t in T if (t.get("usd") or 0) > 0)
    kalah = sum(1 for t in T if (t.get("usd") or 0) < 0)
    beruntun = best = 0
    for t in T:
        beruntun = beruntun + 1 if (t.get("usd") or 0) > 0 else 0
        best = max(best, beruntun)
    terbaik = max(T, key=lambda t: t.get("pnl") or -1e9) if T else None
    rugi = sum(t["usd"] for t in T if (t.get("usd") or 0) < 0)
    untung = sum(t["usd"] for t in T if (t.get("usd") or 0) > 0)
    return dict(mulai=B.get("mulai"), mulai_wib=wib(B["mulai"]) if B.get("mulai") else None, saldo=eq,
                x=round(eq / MODAL_AWAL, 3), transaksi=len(T), buka=len(B.get("buka") or {}), menang=menang,
                kalah=kalah, untung_usd=round(untung, 2), rugi_usd=round(rugi, 2), beruntun=best,
                terbaik=dict(base=terbaik["base"], pnl=terbaik["pnl"]) if terbaik else None,
                kurva=B.get("kurva") or [], kas=round(B.get("kas", MODAL_AWAL), 2))


# --------------------------------------------------------------------------- #
# Utama
# --------------------------------------------------------------------------- #
def bangun(state: dict, results: list, now: datetime, cfg: dict, *, rz: dict, kp: dict | None, model: dict | None,
           pakai_model: bool, ps: dict | None, stage2: list, shorts: list, kand_short: list, pilihan: dict | None,
           pilihan_baru: bool, src_rank: str, demo: bool = False) -> dict:
    D = state.setdefault("desk", {})
    D.setdefault("feed", [])
    riw = sorted(state.get("riwayat", []), key=lambda e: e["ts"])
    nowi = now.isoformat(timespec="seconds")
    perbarui_buku(D, riw, now, cfg)
    tahan = catat_tahan(D, results, stage2, shorts, now, cfg)
    if pilihan_baru and pilihan and pilihan.get("base"):
        sisi = "jual dulu" if pilihan.get("sisi") == "short" else "beli"
        _feed(D, nowi, "pantau", "👀", f"Pantau {pilihan['base']}", f"koin pantauan hari ini · kandidat {sisi}",
              "bukan sinyal", "muted")
    batas = now - timedelta(days=FEED_HARI)
    D["feed"] = sorted([f for f in D["feed"] if _dt(f["ts"]) >= batas], key=lambda f: f["ts"])[-FEED_MAKS:]
    O = otak(rz, kp, model, pakai_model, cfg)
    A = agen(results, cfg, ps, stage2, shorts, kand_short, tahan, D, riw, now, src_rank)
    F, K = fokus_dan_kandidat(results, riw, pilihan, stage2, shorts, kand_short, tahan, O, now)
    keputusan = next((f for f in reversed(D["feed"]) if f["jenis"] in ("tahan", "buka", "lewati")), None)
    O["terakhir"] = dict(judul=keputusan["judul"], detail=keputusan["detail"], wib=wib(keputusan["ts"])) \
        if keputusan else None
    feed = [dict(f, wib=wib(f["ts"])) for f in reversed(D["feed"])][:40]
    if demo:   # mode demo tidak menyimpan apa pun
        state.pop("desk", None)
    return dict(versi=1, waktu=nowi, wib=wib(now, hari=True), jumlah=len(results),
                top_n=int(cfg.get("top_n", 200)), otak=O, agen=A, fokus=F, kandidat=K,
                posisi=posisi_terbuka(riw, D, cfg), saldo=saldo_live(D), uji=uji_ulang(), feed=feed)
