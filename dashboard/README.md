# Dasbor Penjualan 2024

Dasbor interaktif untuk studi kasus [sales-reporting-2024-nang](https://github.com/bushidoways/sales-reporting-2024-nang): 1.500 baris pesanan, 4 channel, Jan–Des 2024. Semua data adalah **data simulasi (dummy)**, bukan data perusahaan nyata.

## Alur data

```
../data_sample/sample_sales_reporting_2024_anonymized.csv
  -> src/analytics.ts       (parse CSV, cek aritmetika harga, hitung KPI)
  -> src/dashboardData.ts   (susun blok angka untuk grafik)
  -> npm run sync-data      (tulis ulang `const DATA` di index.html)
  -> index.html             (render SVG)
```

Teks narasi (headline, kartu peristiwa bulanan) ditulis manual. Kalau CSV berubah, jalankan `npm run sync-data`, lalu cek ulang teksnya.

## Perintah

```bash
npm install
npm run dev         # http://localhost:3000
npm test            # tes angka KPI + cek DATA di index.html sinkron dengan CSV
npm run sync-data   # hitung ulang DATA dari CSV (opsional: path CSV lain)
npm run lint        # type check
npm run build
```

`npm test` gagal dengan pesan `DATA.<blok> out of date` kalau angka di halaman tidak sama dengan hasil hitungan dari CSV.

## Batasan data

Dataset tidak punya HPP, jadi dasbor ini mengukur pendapatan bersih dan porsi harga daftar yang tersisa, bukan margin.
