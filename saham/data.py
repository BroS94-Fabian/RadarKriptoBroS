# -*- coding: utf-8 -*-
"""
DATA SAHAM AS (gratis, tanpa API key)
  - daftar S&P 500  : Wikipedia (cadangan: dataset GitHub datasets/s-and-p-500-companies)
  - harga harian    : Yahoo Finance lewat yfinance (cadangan per saham: Stooq)
  - EPS & riwayat   : Yahoo Finance (laba per saham 12 bulan terakhir + EPS tahunan untuk pertumbuhan)
  - yield obligasi  : Moody's Seasoned Aaa Corporate Bond Yield (FRED, seri DAAA)
"""
from __future__ import annotations

import io
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
WIKI = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
CADANGAN = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv"


def yahoo(sym: str) -> str:
    return sym.replace(".", "-").strip().upper()


def daftar_sp500() -> pd.DataFrame:
    """Kolom: ticker (format Yahoo), nama, sektor, industri, sumber."""
    try:
        r = requests.get(WIKI, headers=UA, timeout=30)
        r.raise_for_status()
        t = pd.read_html(io.StringIO(r.text), attrs={"id": "constituents"})[0]
        df = pd.DataFrame(dict(ticker=t["Symbol"].map(yahoo), nama=t["Security"], sektor=t["GICS Sector"],
                               industri=t["GICS Sub-Industry"]))
        df["sumber"] = "Wikipedia"
    except Exception as ex:
        print(f"  ! daftar S&P 500 dari Wikipedia gagal ({ex}) → pakai cadangan")
        r = requests.get(CADANGAN, headers=UA, timeout=30)
        r.raise_for_status()
        t = pd.read_csv(io.StringIO(r.text))
        df = pd.DataFrame(dict(ticker=t["Symbol"].map(yahoo), nama=t.get("Security", t.get("Name")),
                               sektor=t.get("GICS Sector", t.get("Sector")), industri=t.get("GICS Sub-Industry", "")))
        df["sumber"] = "datasets/s-and-p-500-companies"
    df = df.dropna(subset=["ticker"]).drop_duplicates("ticker").reset_index(drop=True)
    if len(df) < 450:
        raise RuntimeError(f"daftar S&P 500 hanya {len(df)} saham")
    return df


def yield_aaa(cache: str | None = None) -> dict:
    """Yield Aaa terbaru. Urutan: FRED (DAAA harian) → FRED (AAA bulanan) → nilai terakhir yang tersimpan →
    yield obligasi pemerintah AS 10 tahun (Yahoo ^TNX) + selisih rata-rata Aaa 1,2%."""
    import json
    import os
    mulai = (datetime.now(timezone.utc).date().replace(day=1) - pd.Timedelta(days=120)).isoformat()
    for seri in ("DAAA", "AAA"):
        for coba in range(2):
            try:
                r = requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={seri}&cosd={mulai}",
                                 headers=UA, timeout=60)
                r.raise_for_status()
                t = pd.read_csv(io.StringIO(r.text))
                t.columns = ["tanggal", "nilai"]
                t["nilai"] = pd.to_numeric(t["nilai"], errors="coerce")
                t = t.dropna()
                if len(t):
                    out = dict(nilai=float(t["nilai"].iloc[-1]), tanggal=str(t["tanggal"].iloc[-1]),
                               sumber=f"Moody's Seasoned Aaa Corporate Bond Yield (FRED: {seri})")
                    if cache:
                        with open(cache, "w", encoding="utf-8") as f:
                            json.dump(out, f, ensure_ascii=False)
                    return out
            except Exception as ex:
                print(f"  ! FRED {seri} gagal ({ex})")
                time.sleep(5)
    if cache and os.path.exists(cache):
        with open(cache, encoding="utf-8") as f:
            out = json.load(f)
        out["sumber"] += " — nilai tersimpan (FRED tidak bisa diakses)"
        return out
    import yfinance as yf
    tnx = yf.Ticker("^TNX").history(period="10d")["Close"].dropna()
    return dict(nilai=round(float(tnx.iloc[-1]) + 1.2, 2), tanggal=str(tnx.index[-1].date()),
                sumber="perkiraan: yield obligasi AS 10 tahun (^TNX) + 1,2% (FRED tidak bisa diakses)")


def harga(tickers: list[str], mulai: str = "2015-01-01", potong: int = 100) -> dict[str, pd.DataFrame]:
    """Candle harian (disesuaikan split & dividen). Hasil: {ticker: DataFrame time, open, high, low, close, volume}."""
    import yfinance as yf
    out: dict[str, pd.DataFrame] = {}
    for i in range(0, len(tickers), potong):
        grp = tickers[i:i + potong]
        for coba in range(3):
            try:
                d = yf.download(grp, start=mulai, auto_adjust=True, group_by="ticker", threads=True,
                                progress=False, timeout=30)
                break
            except Exception as ex:
                print(f"  ! unduh harga {grp[0]}… gagal ({ex}), coba lagi")
                time.sleep(10 * (coba + 1))
        else:
            continue
        for tk in grp:
            try:
                x = d[tk] if isinstance(d.columns, pd.MultiIndex) else d
                x = x.dropna(subset=["Close"])
                if len(x) < 30:
                    continue
                out[tk] = pd.DataFrame(dict(time=x.index.tz_localize(None) if x.index.tz is not None else x.index,
                                            open=x["Open"].to_numpy(float), high=x["High"].to_numpy(float),
                                            low=x["Low"].to_numpy(float), close=x["Close"].to_numpy(float),
                                            volume=x["Volume"].to_numpy(float))).reset_index(drop=True)
            except Exception:
                pass
        time.sleep(1)
    kurang = [t for t in tickers if t not in out]
    for tk in kurang:   # cadangan Stooq
        try:
            r = requests.get(f"https://stooq.com/q/d/l/?s={tk.lower().replace('-', '.')}.us&i=d", headers=UA, timeout=20)
            t = pd.read_csv(io.StringIO(r.text))
            t = t[pd.to_datetime(t["Date"]) >= pd.Timestamp(mulai)]
            if len(t) >= 30:
                out[tk] = pd.DataFrame(dict(time=pd.to_datetime(t["Date"]), open=t["Open"], high=t["High"], low=t["Low"],
                                            close=t["Close"], volume=t["Volume"])).reset_index(drop=True)
        except Exception:
            pass
    return out


def _eps_tahunan(t, catat: list | None = None) -> list[tuple[str, float]]:
    """EPS tahunan (diluted, cadangan basic) dari laporan laba rugi tahunan Yahoo."""
    for cara in ("get_income_stmt", "income_stmt", "financials"):
        try:
            inc = getattr(t, cara)
            inc = inc(freq="yearly") if callable(inc) else inc
        except Exception as ex:
            if catat is not None:
                catat.append(f"{cara}: {ex}")
            continue
        if inc is None or getattr(inc, "empty", True):
            if catat is not None:
                catat.append(f"{cara}: kosong")
            continue
        idx = {str(i).replace(" ", "").lower(): i for i in inc.index}
        for key in ("dilutedeps", "basiceps"):
            if key in idx:
                s = pd.to_numeric(inc.loc[idx[key]], errors="coerce").dropna()
                if len(s):
                    return sorted([(str(pd.Timestamp(k).date()), float(v)) for k, v in s.items()])
        # cadangan: laba bersih untuk pemegang saham biasa ÷ rata-rata saham (diluted/basic)
        laba = next((idx[k] for k in ("netincomecommonstockholders", "netincome",
                                      "netincomefromcontinuingoperationnetminorityinterest") if k in idx), None)
        saham = next((idx[k] for k in ("dilutedaverageshares", "basicaverageshares") if k in idx), None)
        if laba is not None and saham is not None:
            a = pd.to_numeric(inc.loc[laba], errors="coerce")
            b = pd.to_numeric(inc.loc[saham], errors="coerce")
            s = (a / b).replace([np.inf, -np.inf], np.nan).dropna()
            if len(s):
                return sorted([(str(pd.Timestamp(k).date()), float(v)) for k, v in s.items()])
        # cadangan terakhir: pertumbuhan LABA BERSIH untuk pemegang saham biasa (tanpa efek buyback → lebih konservatif)
        laba = next((idx[k] for k in ("netincomecommonstockholders", "dilutedniavailtocomstockholders", "netincome")
                     if k in idx), None)
        if laba is not None:
            s = pd.to_numeric(inc.loc[laba], errors="coerce").dropna()
            if len(s):
                if catat is not None:
                    catat.append("laba bersih")
                return sorted([(str(pd.Timestamp(k).date()), float(v) / 1e6) for k, v in s.items()])
        if catat is not None:
            catat.append(f"{cara}: baris EPS tidak ada ({sorted(idx)})")
    return []


def fundamental(tickers: list[str], pekerja: int = 6) -> pd.DataFrame:
    """EPS 12 bulan terakhir, harga, valuasi pasar & EPS tahunan (untuk pertumbuhan)."""
    import yfinance as yf

    def satu(tk):
        for coba in range(3):
            try:
                t = yf.Ticker(tk)
                info = t.get_info() or {}
                catat = []
                eps_th = _eps_tahunan(t, catat)
                return dict(ticker=tk, harga=info.get("currentPrice") or info.get("regularMarketPrice"),
                            eps=info.get("trailingEps"), eps_maju=info.get("forwardEps"), pe=info.get("trailingPE"),
                            mcap=info.get("marketCap"), nama_yahoo=info.get("shortName"),
                            mata_uang=info.get("financialCurrency") or info.get("currency"),
                            eps_tahunan=eps_th, dasar_g="laba bersih (juta)" if "laba bersih" in catat else "EPS",
                            catatan_eps="; ".join(c for c in catat if c != "laba bersih")[:300])
            except Exception as ex:
                err = str(ex)
                time.sleep(4 * (coba + 1))
        return dict(ticker=tk, galat=err[:200])
    rows = []
    with ThreadPoolExecutor(max_workers=pekerja) as ex:
        futs = [ex.submit(satu, tk) for tk in tickers]
        for i, f in enumerate(as_completed(futs), 1):
            rows.append(f.result())
            if i % 100 == 0:
                print(f"  fundamental {i}/{len(tickers)}")
    return pd.DataFrame(rows)


def sekarang() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
