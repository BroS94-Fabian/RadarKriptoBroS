# 🌡️ Model Kondisi Pasar

Dibuat 1 Des 2026 11:24 WIB · 132 koin · sinyal 2020-09-17 s/d 2026-10-31 · meme coin tidak ikut

## Putusan

**✅ Model BARU dipakai radar** — di luar sampel 2023-01-01 s/d 2026-10-31: BARU +169.4% (maks turun -21.6%, Sharpe 1.05) vs LAMA +112.8% (maks turun -25.4%, Sharpe 0.72).

Model baru = aturan lama (beli hanya saat BTC tren naik, jual dulu hanya saat BTC tidak tren naik) **ditambah batas skor pasar** yang dipilih dari data: beli → BTC tren naik & skor pasar ≤ +4; jual dulu → BTC tidak tren naik (tanpa batas skor).

## Uji portofolio di luar sampel (2023-01-01 s/d 2026-10-31)

Maks 5 posisi sekaligus, tiap posisi = modal ÷ 5, tanpa leverage. Batas skor untuk tiap tahun uji dipilih hanya dari data tahun-tahun sebelumnya (walk-forward). Saat slot penuh, sinyal dipilih acak (median dari 100 urutan; dalam kurung = terendah…tertinggi).

| Susunan | Total | Per tahun | Maks turun | Sharpe | Transaksi | Menang | Rata-rata/transaksi | Hari ada posisi |
|---|---|---|---|---|---|---|---|---|
| Model LAMA (aturan tetap BTC MA50) | **+112.8%** (+64…+179) | 2023: +27% · 2024: +22% · 2025: +9% · 2026: +28% | -25.4% | 0.72 | 525 dari 998 | 73.9% | +0.86% | 81% |
| Model BARU (aturan lama + batas skor pasar) | **+169.4%** (+108…+237) | 2023: +27% · 2024: +39% · 2025: +14% · 2026: +31% | -21.6% | 1.05 | 424 dari 758 | 75.8% | +1.32% | 78% |
| Model BARU + strategi pendatang | **+163.4%** (+97…+263) | 2023: +27% · 2024: +43% · 2025: +10% · 2026: +31% | -21.6% | 0.98 | 435 dari 802 | 75.7% | +1.25% | 78% |
| LAMA — hanya beli | **+65.7%** (+32…+102) | 2023: +24% · 2024: +23% · 2025: -4% · 2026: +15% | -25.4% | 0.48 | 431 dari 788 | 72.2% | +0.75% | 54% |
| BARU — hanya beli | **+108.6%** (+70…+146) | 2023: +24% · 2024: +40% · 2025: -1% · 2026: +19% | -20.8% | 0.77 | 330 dari 548 | 74.0% | +1.28% | 51% |
| LAMA — hanya jual dulu (short) | **+28.0%** (+16…+43) | 2023: +4% · 2024: +1% · 2025: +13% · 2026: +10% | -7.1% | 0.88 | 99 dari 210 | 80.8% | +1.36% | 34% |
| BARU — hanya jual dulu (short) | **+28.0%** (+16…+43) | 2023: +4% · 2024: +1% · 2025: +13% · 2026: +10% | -7.1% | 0.88 | 99 dari 210 | 80.8% | +1.36% | 34% |
| Percobaan 1 (ambang skor per strategi, syarat t ≥ 2) — gagal | **-30.3%** (-36…-21) | 2023: +0% · 2024: -30% · 2025: +0% · 2026: -1% | -30.3% | -0.95 | 43 dari 83 | 48.2% | -3.93% | 8% |
| Tanpa filter pasar (3 strategi live, semua kondisi) | **-1.8%** (-35…+49) | 2023: -2% · 2024: +20% · 2025: -22% · 2026: +4% | -43.0% | 0.01 | 729 dari 1524 | 70.4% | +0.12% | 94% |
| Pembanding: beli & tahan BTC | +258.8% | 2023: +154% · 2024: +112% · 2025: -7% · 2026: -33% | -53.0% | 0.73 | - | - | - | 100% |

Perbandingan berpasangan (urutan acak yang sama untuk kedua model, 100 urutan): model baru lebih tinggi total untungnya di **100 dari 100**, Sharpe lebih tinggi di 100, penurunan maksimum lebih kecil di 86; selisih total (median) +50.4 poin.

Dengan maks 3 posisi: Model LAMA +144.1% (maks turun -32.4%, Sharpe 0.75) · Model BARU +201.9% (maks turun -20.7%, Sharpe 1.0)

Dengan maks 10 posisi: Model LAMA +90.9% (maks turun -18.8%, Sharpe 0.72) · Model BARU +96.0% (maks turun -18.8%, Sharpe 0.91) · Model BARU + strategi pendatang +97.4% (maks turun -18.8%, Sharpe 0.9)

### Aturan yang terpilih tiap tahun uji

| Tahun uji | Sisi | Batas terpilih dari data sebelumnya | Sharpe latih tiap batas | Hasil di tahun uji (model baru) | Bila tanpa batas (aturan lama) | Pendatang yang masuk |
|---|---|---|---|---|---|---|
| 2023 | beli | BTC tren naik (tanpa batas skor) | tanpa: 2.11 · ≤+5: 2.18 · ≤+4: 1.95 · ≤+3: 2.12 · ≤+2: 1.97 | +0.15% (258, menang 70.9%) | +0.15% (258, menang 70.9%) | - |
| 2023 | jual dulu | BTC tidak tren naik (tanpa batas skor) | data latih kurang | +1.79% (12, menang 91.7%) | +1.79% (12, menang 91.7%) | - |
| 2024 | beli | BTC tren naik & skor pasar ≤ +3 | tanpa: 1.45 · ≤+5: 1.56 · ≤+4: 1.56 · ≤+3: 1.67 · ≤+2: 1.7 · ≤+1: 1.35 | +4.25% (133, menang 83.5%) | +2.85% (252, menang 81.3%) | Tembus atap dasar + volume |
| 2024 | jual dulu | BTC tidak tren naik (tanpa batas skor) | data latih kurang | +1.15% (24, menang 75.0%) | +1.15% (24, menang 75.0%) | - |
| 2025 | beli | BTC tren naik & skor pasar ≤ +3 | tanpa: 1.21 · ≤+5: 1.25 · ≤+4: 1.3 · ≤+3: 1.45 · ≤+2: 1.44 · ≤+1: 1.32 | -1.65% (71, menang 62.0%) | -1.62% (103, menang 63.1%) | Tembus atap dasar + volume |
| 2025 | jual dulu | BTC tidak tren naik (tanpa batas skor) | tanpa: 1.0 · ≤+1: 1.0 · ≤-1: 0.65 · ≤-2: 0.44 · ≤-3: 0.41 | +3.52% (135, menang 91.9%) | +3.52% (135, menang 91.9%) | - |
| 2026 | beli | BTC tren naik & skor pasar ≤ +3 | tanpa: 0.99 · ≤+5: 1.04 · ≤+4: 1.11 · ≤+3: 1.21 · ≤+2: 1.23 · ≤+1: 1.11 | +2.50% (86, menang 77.9%) | +1.44% (175, menang 74.3%) | - |
| 2026 | jual dulu | BTC tidak tren naik (tanpa batas skor) | tanpa: 0.95 · ≤+1: 0.92 · ≤-1: 0.68 · ≤-2: 0.49 · ≤-3: 0.75 | +0.06% (39, menang 71.8%) | +0.06% (39, menang 71.8%) | - |

### Uji kepekaan: batas beli dipasang tetap sepanjang 2023–2026 (BUKAN walk-forward)

Untuk melihat apakah hasil bergantung pada satu angka batas saja. Sisi jual dulu memakai aturan lama.

| Beli hanya bila skor pasar | Total | Per tahun | Maks turun | Sharpe | Transaksi | Menang | Rata-rata/transaksi |
|---|---|---|---|---|---|---|---|
| tanpa batas (= model lama) | +112.8% | 2023: +27% · 2024: +22% · 2025: +9% · 2026: +28% | -25.4% | 0.72 | 525 | 73.9% | +0.86% |
| ≤ +5 | +123.7% | 2023: +30% · 2024: +25% · 2025: +9% · 2026: +25% | -25.4% | 0.77 | 519 | 74.0% | +0.92% |
| ≤ +4 | +163.6% | 2023: +30% · 2024: +35% · 2025: +13% · 2026: +31% | -20.2% | 0.99 | 426 | 75.7% | +1.28% |
| ≤ +3 | +182.9% | 2023: +36% · 2024: +38% · 2025: +14% · 2026: +31% | -14.1% | 1.19 | 358 | 77.2% | +1.61% |
| ≤ +2 | +153.2% | 2023: +27% · 2024: +25% · 2025: +22% · 2026: +31% | -12.2% | 1.41 | 277 | 79.1% | +1.82% |
| ≤ +1 | +116.8% | 2023: +17% · 2024: +20% · 2025: +23% · 2026: +26% | -12.2% | 1.4 | 227 | 78.5% | +1.82% |

## Kenapa: hasil sinyal menurut kondisi pasar (seluruh data 2020–2026)

Sinyal beli live (🟢 radar + 🟩 awal Stage 2) **saat BTC tren naik**, dan sinyal 🔻 jual dulu **saat BTC tidak tren naik**:

| | sangat lemah (≤−4) | lemah (−3…−2) | campuran (−1…+1) | kuat (+2…+3) | sangat kuat (≥+4) |
|---|---|---|---|---|---|
| Sinyal beli | - | +4.16% (34, menang 70.6%) | +3.18% (159, menang 81.8%) | +1.76% (268, menang 78.4%) | +0.35% (497, menang 71.8%) |
| ↳ pembanding: beli acak | +4.04% (31, menang 93.5%) | +1.10% (1440, menang 76.4%) | +0.20% (4063, menang 72.1%) | -0.05% (4512, menang 71.7%) | -0.73% (5228, menang 68.1%) |
| ↳ jumlah hari | 3 | 70 | 286 | 334 | 444 |
| Sinyal jual dulu | +1.47% (130, menang 81.5%) | +3.90% (77, menang 93.5%) | +5.85% (17, menang 94.1%) | +1.95% (3, menang 100.0%) | - |
| ↳ pembanding: short acak | -0.43% (9727, menang 70.8%) | +0.47% (4826, menang 74.9%) | +0.56% (2830, menang 75.3%) | +1.54% (449, menang 79.3%) | +1.60% (119, menang 80.7%) |
| ↳ jumlah hari | 654 | 381 | 271 | 64 | 19 |

## Model akhir (dilatih dari semua data)

- **Beli** boleh jalan saat: BTC tren naik & skor pasar ≤ +4
- **Jual dulu** boleh jalan saat: BTC tidak tren naik (tanpa batas skor)

| Strategi | Sisi | Status | Sinyal di kondisi yang diizinkan | Menang | Rata-rata bersih |
|---|---|---|---|---|---|
| 🟢 Sinyal radar (skor ≥55) | beli | ✅ aktif | 245 | 73.9% | +2.36% |
| 🟩 Awal Stage 2 | beli | ✅ aktif | 426 | 79.8% | +1.64% |
| Tembus atap dasar + volume | beli | ✖ tidak aktif | 204 | 77.9% | +1.61% |
| Pullback Stage 2 ke Fibonacci | beli | ✖ tidak aktif | 447 | 70.0% | -0.03% |
| 🔻 Pantulan Stage 4 ke Fibonacci | jual dulu | ✅ aktif | 227 | 86.8% | +2.63% |
| Awal Stage 4 | jual dulu | ✖ tidak aktif | 1144 | 74.0% | +0.03% |
| Jebol lantai puncak + volume | jual dulu | ✖ tidak aktif | 60 | 73.3% | -0.75% |
| 🔴 Sinyal radar turun | jual dulu | ✖ tidak aktif | 68 | 61.8% | -2.06% |

## Hasil tiap strategi menurut kondisi pasar (semua arah BTC, deskriptif)

Jumlah hari per kondisi: sangat lemah (≤−4) 657 · lemah (−3…−2) 451 · campuran (−1…+1) 557 · kuat (+2…+3) 398 · sangat kuat (≥+4) 463

| Strategi | sangat lemah (≤−4) | lemah (−3…−2) | campuran (−1…+1) | kuat (+2…+3) | sangat kuat (≥+4) | Semua |
|---|---|---|---|---|---|---|
| 🟢 Sinyal radar (skor ≥55) | -1.34% (137, menang 60.6%) | +1.14% (121, menang 72.7%) | +1.14% (148, menang 70.3%) | +0.21% (114, menang 65.8%) | +0.59% (70, menang 64.3%) | +0.32% (590, menang 66.9%) |
| 🟩 Awal Stage 2 | -0.01% (53, menang 71.7%) | -1.38% (44, menang 65.9%) | +1.07% (124, menang 76.6%) | +1.50% (198, menang 78.8%) | +0.17% (432, menang 72.2%) | +0.52% (851, menang 74.0%) |
| Tembus atap dasar + volume | -5.35% (11, menang 45.5%) | +4.44% (10, menang 90.0%) | +2.58% (40, menang 82.5%) | +1.61% (97, menang 79.4%) | -0.13% (152, menang 71.1%) | +0.73% (310, menang 74.8%) |
| Pullback Stage 2 ke Fibonacci | -1.45% (58, menang 67.2%) | +0.06% (93, menang 74.2%) | -1.12% (241, menang 64.3%) | +0.75% (210, menang 74.3%) | -0.78% (255, menang 65.5%) | -0.46% (857, menang 68.4%) |
| 🔻 Pantulan Stage 4 ke Fibonacci | +1.47% (130, menang 81.5%) | +3.95% (85, menang 94.1%) | -3.04% (63, menang 55.6%) | -5.20% (98, menang 45.9%) | -1.01% (23, menang 73.9%) | -0.50% (399, menang 70.9%) |
| Awal Stage 4 | -0.77% (736, menang 68.8%) | +0.73% (512, menang 79.9%) | -1.11% (248, menang 65.7%) | +0.30% (37, menang 73.0%) | +1.12% (27, menang 81.5%) | -0.27% (1560, menang 72.2%) |
| Jebol lantai puncak + volume | +0.07% (27, menang 74.1%) | -0.12% (19, menang 78.9%) | +0.04% (23, menang 73.9%) | +2.03% (1, menang 100.0%) | - | +0.04% (70, menang 75.7%) |
| 🔴 Sinyal radar turun | -2.80% (40, menang 57.5%) | -2.96% (28, menang 46.4%) | -0.12% (33, menang 66.7%) | -0.98% (14, menang 57.1%) | +2.83% (15, menang 80.0%) | -1.31% (130, menang 60.0%) |
| Pembanding: beli acak | -0.52% (9758, menang 68.9%) | -0.75% (6266, menang 67.3%) | -0.47% (6893, menang 68.7%) | -0.35% (4961, menang 70.1%) | -0.82% (5347, menang 67.5%) | -0.58% (33225, menang 68.5%) |
| Pembanding: short acak | -0.45% (9758, menang 70.7%) | -0.29% (6266, menang 70.9%) | -0.71% (6893, menang 68.8%) | -0.98% (4961, menang 67.0%) | -0.09% (5347, menang 73.2%) | -0.49% (33225, menang 70.2%) |

## Kondisi pasar pada akhir data

2026-11-30: skor **-4** (🔴🔴 SANGAT LEMAH) · BTC turun · koin di atas MA50 4% · Stage 2 2% · Stage 4 78%

## Catatan jujur

- **Percobaan 1 gagal.** Rancangan pertama (tiap strategi boleh jalan mulai skor tertentu, dengan syarat statistik ketat) hampir tidak pernah bertransaksi dan rugi; hasilnya tetap dicantumkan di tabel. Model versi 2 dirancang SETELAH melihat hasil itu, jadi angka ujinya tidak sebersih uji buta. Pegangannya: batas dipilih walk-forward, hasilnya mirip untuk batas +2, +3 dan +4, dan polanya sama di data 2020–2022 yang tidak dipakai sebagai tahun uji.
- Skor pasar memakai ambang bulat yang ditetapkan di muka; yang dipilih dari data hanya batas skor per sisi.
- Model lama disetel memakai data 2024–2026 (beli) dan 2020–2026 (short), jadi di uji ini model lama diuntungkan.
- Daftar koin = top CMC saat ini (koin yang sudah mati tidak ikut): hasil beli cenderung terlalu bagus, hasil short terlalu jelek.
- Untung-rugi dicatat saat posisi ditutup; penurunan sementara di tengah posisi tidak terlihat di 'maks turun'.
- Biaya: beli/jual 0,1% + pajak jual 0,21%; short 0,1% + 0,1% + pajak 0,21% + funding 0,03%/hari.
- Statistik masa lalu, bukan jaminan. Bukan ajakan beli/jual.
