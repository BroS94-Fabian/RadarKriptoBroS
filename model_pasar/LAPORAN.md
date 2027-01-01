# 🌡️ Model Kondisi Pasar

Dibuat 1 Jan 2027 17:02 WIB · 133 koin · sinyal 2020-09-17 s/d 2026-12-01 · meme coin tidak ikut

## Putusan

**✅ Model BARU dipakai radar** — di luar sampel 2023-01-01 s/d 2026-12-01: BARU +147.9% (maks turun -22.1%, Sharpe 0.94) vs LAMA +94.2% (maks turun -26.1%, Sharpe 0.64).

Model baru = aturan lama (beli hanya saat BTC tren naik, jual dulu hanya saat BTC tidak tren naik) **ditambah batas skor pasar** yang dipilih dari data: beli → BTC tren naik & skor pasar ≤ +3; jual dulu → BTC tidak tren naik (tanpa batas skor).

## Uji portofolio di luar sampel (2023-01-01 s/d 2026-12-01)

Maks 5 posisi sekaligus, tiap posisi = modal ÷ 5, tanpa leverage. Batas skor untuk tiap tahun uji dipilih hanya dari data tahun-tahun sebelumnya (walk-forward). Saat slot penuh, sinyal dipilih acak (median dari 100 urutan; dalam kurung = terendah…tertinggi).

| Susunan | Total | Per tahun | Maks turun | Sharpe | Transaksi | Menang | Rata-rata/transaksi | Hari ada posisi |
|---|---|---|---|---|---|---|---|---|
| Model LAMA (aturan tetap BTC MA50) | **+94.2%** (+46…+149) | 2023: +22% · 2024: +21% · 2025: +10% · 2026: +20% · 2027: +0% | -26.1% | 0.64 | 529 dari 1007 | 73.7% | +0.76% | 80% |
| Model BARU (aturan lama + batas skor pasar) | **+147.9%** (+96…+210) | 2023: +24% · 2024: +41% · 2025: +14% · 2026: +21% · 2027: +0% | -22.1% | 0.94 | 421 dari 754 | 75.7% | +1.21% | 76% |
| Model BARU + strategi pendatang | **+176.0%** (+121…+272) | 2023: +24% · 2024: +46% · 2025: +10% · 2026: +36% · 2027: +0% | -22.1% | 1.02 | 446 dari 849 | 76.0% | +1.27% | 76% |
| LAMA — hanya beli | **+57.2%** (+21…+89) | 2023: +20% · 2024: +22% · 2025: -4% · 2026: +13% · 2027: +0% | -26.1% | 0.42 | 432 dari 795 | 72.1% | +0.68% | 53% |
| BARU — hanya beli | **+101.6%** (+60…+142) | 2023: +22% · 2024: +42% · 2025: -2% · 2026: +15% · 2027: +0% | -21.6% | 0.71 | 325 dari 542 | 74.1% | +1.23% | 49% |
| LAMA — hanya jual dulu (short) | **+21.1%** (+10…+37) | 2023: +4% · 2024: +1% · 2025: +10% · 2026: +5% · 2027: +0% | -7.3% | 0.68 | 103 dari 212 | 78.9% | +1.01% | 34% |
| BARU — hanya jual dulu (short) | **+21.1%** (+10…+37) | 2023: +4% · 2024: +1% · 2025: +10% · 2026: +5% · 2027: +0% | -7.3% | 0.68 | 103 dari 212 | 78.9% | +1.01% | 34% |
| Percobaan 1 (ambang skor per strategi, syarat t ≥ 2) — gagal | **-16.1%** (-28…-5) | 2023: +0% · 2024: -25% · 2025: +2% · 2026: +9% · 2027: +0% | -36.3% | -0.22 | 175 dari 290 | 67.1% | -0.32% | 24% |
| Tanpa filter pasar (3 strategi live, semua kondisi) | **-34.0%** (-55…+9) | 2023: -3% · 2024: +15% · 2025: -23% · 2026: -24% · 2027: +0% | -52.6% | -0.26 | 756 dari 1562 | 69.3% | -0.15% | 94% |
| Pembanding: beli & tahan BTC | +197.2% | 2023: +154% · 2024: +112% · 2025: -7% · 2026: -44% | -65.4% | 0.62 | - | - | - | 100% |

Perbandingan berpasangan (urutan acak yang sama untuk kedua model, 100 urutan): model baru lebih tinggi total untungnya di **100 dari 100**, Sharpe lebih tinggi di 100, penurunan maksimum lebih kecil di 100; selisih total (median) +54.2 poin.

Dengan maks 3 posisi: Model LAMA +99.4% (maks turun -35.8%, Sharpe 0.56) · Model BARU +164.4% (maks turun -20.2%, Sharpe 0.85)

Dengan maks 10 posisi: Model LAMA +81.3% (maks turun -19.4%, Sharpe 0.67) · Model BARU +91.1% (maks turun -18.5%, Sharpe 0.87) · Model BARU + strategi pendatang +108.7% (maks turun -18.5%, Sharpe 0.94)

### Aturan yang terpilih tiap tahun uji

| Tahun uji | Sisi | Batas terpilih dari data sebelumnya | Sharpe latih tiap batas | Hasil di tahun uji (model baru) | Bila tanpa batas (aturan lama) | Pendatang yang masuk |
|---|---|---|---|---|---|---|
| 2023 | beli | BTC tren naik & skor pasar ≤ +5 | tanpa: 2.01 · ≤+5: 2.1 · ≤+4: 2.04 · ≤+3: 2.18 · ≤+2: 1.93 | +0.09% (255, menang 70.2%) | -0.03% (265, menang 69.8%) | - |
| 2023 | jual dulu | BTC tidak tren naik (tanpa batas skor) | data latih kurang | +1.79% (12, menang 91.7%) | +1.79% (12, menang 91.7%) | - |
| 2024 | beli | BTC tren naik & skor pasar ≤ +3 | tanpa: 1.35 · ≤+5: 1.44 · ≤+4: 1.52 · ≤+3: 1.71 · ≤+2: 1.66 · ≤+1: 1.21 | +4.52% (133, menang 84.2%) | +2.94% (252, menang 81.3%) | Tembus atap dasar + volume |
| 2024 | jual dulu | BTC tidak tren naik (tanpa batas skor) | data latih kurang | +1.15% (24, menang 75.0%) | +1.15% (24, menang 75.0%) | - |
| 2025 | beli | BTC tren naik & skor pasar ≤ +3 | tanpa: 1.11 · ≤+5: 1.15 · ≤+4: 1.23 · ≤+3: 1.41 · ≤+2: 1.49 · ≤+1: 1.22 | -1.55% (69, menang 62.3%) | -1.55% (101, menang 63.4%) | Tembus atap dasar + volume |
| 2025 | jual dulu | BTC tidak tren naik (tanpa batas skor) | tanpa: 0.93 · ≤+1: 0.93 · ≤-1: 0.53 · ≤-2: 0.34 · ≤-3: 0.52 | +3.59% (132, menang 91.7%) | +3.59% (132, menang 91.7%) | - |
| 2026 | beli | BTC tren naik & skor pasar ≤ +3 | tanpa: 0.91 · ≤+5: 0.95 · ≤+4: 1.04 · ≤+3: 1.17 · ≤+2: 1.26 · ≤+1: 0.96 | +2.21% (85, menang 80.0%) | +1.45% (177, menang 76.3%) | Tembus atap dasar + volume |
| 2026 | jual dulu | BTC tidak tren naik (tanpa batas skor) | tanpa: 0.87 · ≤+1: 0.84 · ≤-1: 0.57 · ≤-2: 0.38 · ≤-3: 0.75 | -0.72% (44, menang 68.2%) | -0.72% (44, menang 68.2%) | - |

### Uji kepekaan: batas beli dipasang tetap sepanjang 2023–2026 (BUKAN walk-forward)

Untuk melihat apakah hasil bergantung pada satu angka batas saja. Sisi jual dulu memakai aturan lama.

| Beli hanya bila skor pasar | Total | Per tahun | Maks turun | Sharpe | Transaksi | Menang | Rata-rata/transaksi |
|---|---|---|---|---|---|---|---|
| tanpa batas (= model lama) | +94.2% | 2023: +22% · 2024: +21% · 2025: +10% · 2026: +20% · 2027: +0% | -26.1% | 0.64 | 529 | 73.7% | +0.76% |
| ≤ +5 | +111.8% | 2023: +24% · 2024: +21% · 2025: +10% · 2026: +24% · 2027: +0% | -26.1% | 0.71 | 525 | 74.0% | +0.85% |
| ≤ +4 | +139.8% | 2023: +26% · 2024: +34% · 2025: +14% · 2026: +26% · 2027: +0% | -19.9% | 0.9 | 428 | 75.6% | +1.16% |
| ≤ +3 | +161.7% | 2023: +35% · 2024: +40% · 2025: +14% · 2026: +21% · 2027: +0% | -12.1% | 1.09 | 357 | 77.1% | +1.49% |
| ≤ +2 | +144.3% | 2023: +25% · 2024: +24% · 2025: +24% · 2026: +26% · 2027: +0% | -11.8% | 1.35 | 276 | 79.1% | +1.74% |
| ≤ +1 | +95.6% | 2023: +15% · 2024: +18% · 2025: +20% · 2026: +21% · 2027: +0% | -13.5% | 1.17 | 226 | 77.9% | +1.60% |

## Kenapa: hasil sinyal menurut kondisi pasar (seluruh data 2020–2026)

Sinyal beli live (🟢 radar + 🟩 awal Stage 2) **saat BTC tren naik**, dan sinyal 🔻 jual dulu **saat BTC tidak tren naik**:

| | sangat lemah (≤−4) | lemah (−3…−2) | campuran (−1…+1) | kuat (+2…+3) | sangat kuat (≥+4) |
|---|---|---|---|---|---|
| Sinyal beli | +7.07% (1, menang 100.0%) | +5.52% (31, menang 74.2%) | +3.00% (151, menang 81.5%) | +1.68% (271, menang 78.2%) | +0.34% (513, menang 71.9%) |
| ↳ pembanding: beli acak | +4.15% (39, menang 94.9%) | +1.34% (1448, menang 77.8%) | +0.01% (4068, menang 71.1%) | +0.01% (4545, menang 72.1%) | -0.78% (5420, menang 67.7%) |
| ↳ jumlah hari | 4 | 70 | 288 | 326 | 449 |
| Sinyal jual dulu | +1.23% (131, menang 80.2%) | +3.75% (76, menang 92.1%) | +5.44% (19, menang 94.7%) | +1.97% (2, menang 100.0%) | - |
| ↳ pembanding: short acak | -0.30% (10264, menang 71.3%) | +0.50% (5107, menang 75.2%) | +0.84% (2991, menang 76.7%) | +1.85% (496, menang 81.2%) | +0.53% (91, menang 75.8%) |
| ↳ jumlah hari | 662 | 403 | 272 | 66 | 17 |

## Model akhir (dilatih dari semua data)

- **Beli** boleh jalan saat: BTC tren naik & skor pasar ≤ +3
- **Jual dulu** boleh jalan saat: BTC tidak tren naik (tanpa batas skor)

| Strategi | Sisi | Status | Sinyal di kondisi yang diizinkan | Menang | Rata-rata bersih |
|---|---|---|---|---|---|
| 🟢 Sinyal radar (skor ≥55) | beli | ✅ aktif | 210 | 75.2% | +2.60% |
| 🟩 Awal Stage 2 | beli | ✅ aktif | 244 | 82.4% | +2.22% |
| Tembus atap dasar + volume | beli | ✖ tidak aktif | 130 | 79.2% | +2.01% |
| Pullback Stage 2 ke Fibonacci | beli | ✖ tidak aktif | 308 | 75.6% | +0.52% |
| 🔻 Pantulan Stage 4 ke Fibonacci | jual dulu | ✅ aktif | 228 | 85.5% | +2.43% |
| Awal Stage 4 | jual dulu | ✖ tidak aktif | 1250 | 75.6% | +0.40% |
| Jebol lantai puncak + volume | jual dulu | ✖ tidak aktif | 60 | 73.3% | -0.75% |
| 🔴 Sinyal radar turun | jual dulu | ✖ tidak aktif | 67 | 61.2% | -2.26% |

## Hasil tiap strategi menurut kondisi pasar (semua arah BTC, deskriptif)

Jumlah hari per kondisi: sangat lemah (≤−4) 666 · lemah (−3…−2) 473 · campuran (−1…+1) 560 · kuat (+2…+3) 392 · sangat kuat (≥+4) 466

| Strategi | sangat lemah (≤−4) | lemah (−3…−2) | campuran (−1…+1) | kuat (+2…+3) | sangat kuat (≥+4) | Semua |
|---|---|---|---|---|---|---|
| 🟢 Sinyal radar (skor ≥55) | -1.95% (147, menang 57.8%) | +1.34% (122, menang 73.8%) | +0.42% (156, menang 66.0%) | +0.31% (117, menang 67.5%) | +0.22% (71, menang 63.4%) | -0.01% (613, menang 65.6%) |
| 🟩 Awal Stage 2 | +0.11% (56, menang 71.4%) | -1.24% (43, menang 67.4%) | +0.94% (123, menang 76.4%) | +1.38% (193, menang 78.2%) | +0.22% (447, menang 72.5%) | +0.50% (862, menang 74.0%) |
| Tembus atap dasar + volume | -5.35% (11, menang 45.5%) | +2.95% (9, menang 88.9%) | +3.03% (42, menang 83.3%) | +1.44% (97, menang 78.4%) | +0.14% (156, menang 72.4%) | +0.82% (315, menang 75.2%) |
| Pullback Stage 2 ke Fibonacci | -1.26% (57, menang 68.4%) | +0.19% (95, menang 74.7%) | -1.33% (254, menang 63.0%) | +0.93% (215, menang 76.3%) | -0.83% (257, menang 65.4%) | -0.46% (878, menang 68.6%) |
| 🔻 Pantulan Stage 4 ke Fibonacci | +1.24% (132, menang 80.3%) | +3.81% (84, menang 92.9%) | -2.96% (64, menang 56.2%) | -5.15% (100, menang 46.0%) | -1.81% (24, menang 70.8%) | -0.66% (404, menang 70.0%) |
| Awal Stage 4 | -0.29% (819, menang 70.9%) | +1.01% (553, menang 81.0%) | -1.27% (236, menang 64.8%) | -0.44% (40, menang 70.0%) | +1.63% (26, menang 84.6%) | +0.02% (1674, menang 73.6%) |
| Jebol lantai puncak + volume | +0.07% (27, menang 74.1%) | -0.83% (10, menang 70.0%) | +0.17% (31, menang 77.4%) | +1.94% (2, menang 100.0%) | - | +0.04% (70, menang 75.7%) |
| 🔴 Sinyal radar turun | -3.27% (41, menang 56.1%) | -3.06% (27, menang 48.1%) | +0.48% (30, menang 66.7%) | -0.77% (15, menang 60.0%) | +1.87% (16, menang 75.0%) | -1.42% (129, menang 59.7%) |
| Pembanding: beli acak | -0.71% (10303, menang 67.8%) | -0.80% (6555, menang 67.0%) | -0.70% (7059, menang 67.6%) | -0.36% (5041, menang 70.0%) | -0.82% (5511, menang 67.5%) | -0.69% (34469, menang 67.9%) |
| Pembanding: short acak | -0.32% (10303, menang 71.2%) | -0.27% (6555, menang 71.2%) | -0.47% (7059, menang 70.0%) | -0.99% (5041, menang 67.1%) | -0.15% (5511, menang 72.8%) | -0.41% (34469, menang 70.6%) |

## Kondisi pasar pada akhir data

2026-12-31: skor **-4** (🔴🔴 SANGAT LEMAH) · BTC turun · koin di atas MA50 20% · Stage 2 2% · Stage 4 71%

## Catatan jujur

- **Percobaan 1 gagal.** Rancangan pertama (tiap strategi boleh jalan mulai skor tertentu, dengan syarat statistik ketat) hampir tidak pernah bertransaksi dan rugi; hasilnya tetap dicantumkan di tabel. Model versi 2 dirancang SETELAH melihat hasil itu, jadi angka ujinya tidak sebersih uji buta. Pegangannya: batas dipilih walk-forward, hasilnya mirip untuk batas +2, +3 dan +4, dan polanya sama di data 2020–2022 yang tidak dipakai sebagai tahun uji.
- Skor pasar memakai ambang bulat yang ditetapkan di muka; yang dipilih dari data hanya batas skor per sisi.
- Model lama disetel memakai data 2024–2026 (beli) dan 2020–2026 (short), jadi di uji ini model lama diuntungkan.
- Daftar koin = top CMC saat ini (koin yang sudah mati tidak ikut): hasil beli cenderung terlalu bagus, hasil short terlalu jelek.
- Untung-rugi dicatat saat posisi ditutup; penurunan sementara di tengah posisi tidak terlihat di 'maks turun'.
- Biaya: beli/jual 0,1% + pajak jual 0,21%; short 0,1% + 0,1% + pajak 0,21% + funding 0,03%/hari.
- Statistik masa lalu, bukan jaminan. Bukan ajakan beli/jual.
