# Uji sinyal saham AS (S&P 500) — 2026-12-15

Aturan ditetapkan sebelum uji (lihat docstring `saham/backtest.py`). Data 498 saham, 2014-01-02 s/d 2026-12-14, 17688 event beli.

## Putusan: **TIDAK LOLOS → hanya pantauan di halaman**

| Di luar sampel 2019-01-01 s/d 2026-12-14 | Sinyal saham (maks 10 posisi) | SPY beli & tahan |
|---|---|---|
| Total | +30,5% | +212,4% |
| Per tahun (CAGR) | +3,4% | +15,4% |
| Penurunan terdalam | −30,2% | −33,7% |
| Sharpe | 0.32 | 0.91 |
| Transaksi · menang · rata-rata bersih | 4026 · 62.4% · +0,86% (t 2.71) | — |

Syarat: sharpe ❌ · rata ✅ · maxdd ✅

| Tahun uji | Kombinasi terpilih dari data latih | Latih: transaksi · rata-rata · t |
|---|---|---|
| 2019 | pullback_fib · semua · TP1 +10% (jual 50%) · TP2 +20% · SL −6% · maks 60 hari bursa | 1172 · +1,03% · 2.63 |
| 2020 | semua_event · semua · TP1 +10% (jual 50%) · TP2 +20% · SL −12% · maks 60 hari bursa | 6669 · +1,34% · 2.93 |
| 2021 | pullback_fib · semua · TP1 +8% (jual 50%) · TP2 +16% · SL −12% · maks 60 hari bursa | 1723 · +0,68% · 3.25 |
| 2022 | pullback_fib · semua · TP1 +8% (jual 50%) · TP2 +16% · SL −12% · maks 60 hari bursa | 2177 · +1,18% · 3.62 |
| 2023 | pullback_fib · semua · TP1 +5% (jual 50%) · TP2 +10% · SL −12% · maks 60 hari bursa | 2572 · +0,58% · 3.44 |
| 2024 | pullback_fib · semua · TP1 +5% (jual 50%) · TP2 +10% · SL −12% · maks 60 hari bursa | 2830 · +0,45% · 3.44 |
| 2025 | pullback_fib · semua · TP1 +8% (jual 50%) · TP2 +16% · SL −12% · maks 60 hari bursa | 3178 · +0,94% · 3.75 |
| 2026 | pullback_fib · semua · TP1 +8% (jual 50%) · TP2 +16% · SL −12% · maks 60 hari bursa | 3562 · +0,80% · 4.26 |

Per tahun (portofolio vs SPY): 2019 +11,0% / +31,1% · 2020 −5,6% / +18,3% · 2021 +15,0% / +28,7% · 2022 −5,4% / −18,2% · 2023 +1,5% / +26,2% · 2024 +21,6% / +24,9% · 2025 −8,7% / +17,7% · 2026 +1,5% / +3,1%

Model sekarang (latih sampai 2026-12-14): pullback_fib · filter semua · TP1 +8% (jual 50%) · TP2 +16% · SL −12% · maks 60 hari bursa

Catatan: daftar saham = anggota S&P 500 saat ini (bias penyintas → hasil cenderung terlalu bagus). Biaya 0,2% per sisi, tanpa pajak. Statistik masa lalu, bukan jaminan.
