---
name: sales-report
description: Turns a sales export (CSV or Excel, one row per order line) into a checked monthly sales report with MoM and YoY growth, channel mix, top products and charts. Use when the user shares a sales, orders or transactions file and asks for a sales summary, monthly report, revenue trend, channel breakdown or "how did we do". Checks data quality first (duplicates, unreadable dates, negative or non-numeric amounts, empty fields) and reports what it found before any numbers.
summary: Turn a CSV or Excel order export into a checked monthly sales report with data-quality flags, MoM and YoY growth, channel mix, top products and charts.
version: 1.1.0
tags:
  - sales-report
  - ecommerce
  - retail-analytics
  - kpi
  - pandas
keywords:
  - monthly sales report
  - revenue trend
  - channel mix
  - month over month
  - year over year
  - data quality check
use_cases:
  - Monthly sales summary from a marketplace or POS export
  - Check a sales file for duplicates and bad dates before reporting
  - Compare revenue by sales channel
  - Find which products carry most of the revenue
---

# Sales report

Run the bundled script on the user's file, read what it produced, then explain the result. The script does every calculation. Do not recompute numbers yourself and do not invent figures that are not in the outputs.

## 1. Check the input

The file needs one row per order line. These columns are required, under any of the header names the script knows (English or Indonesian, e.g. `Tanggal`, `No Pesanan`, `Nama Produk`, `Jumlah`, `Total Pembayaran`):

| Standard name | Meaning |
|---|---|
| `Date` | Order date |
| `Order#` | Order or invoice ID, repeated on every line of the same order |
| `Product Name` | Product |
| `QTY` | Units on the line |
| `Grand Total` | What the customer paid for the line, after discount and voucher |

Optional: `Type` (sales channel, defaults to "All"), `Retail` (unit list price, needed for the discount rate), `Discount` and `Voucher` (line amounts, default 0).

Amounts may be plain numbers or text like `Rp 1.250.000`. Slash dates like `05/12/2024` are read day first.

## 2. Run it

The script is `sales_report.py`, bundled with this skill (in the GitHub repo it is `src/sales_report.py`). It is one self-contained file. It needs Python 3.10+ with pandas, numpy, matplotlib and openpyxl; if any is missing, install them first:

```bash
pip install pandas numpy matplotlib openpyxl
python sales_report.py --input <file> --out <output folder>
```

If it stops with `Missing required columns`, the error lists the headers it found. Pick the matching ones and rerun with `--map`, for example:

```bash
python sales_report.py --input orders.xlsx --out out --map "Tgl Bayar=Date,No Resi=Order#"
```

If no header plausibly matches a required column, ask the user which column holds it. Do not guess between two candidates.

## 3. Read the outputs

In the output folder:

- `report.md`: the full report (data quality, headline, monthly table, channel mix, top products, chart links). Start here.
- `validation.csv`: the data-quality findings, with example spreadsheet row numbers.
- `monthly_kpis.csv`, `channel_mix.csv`, `product_top200.csv`, `day_of_month_pattern.csv`, `summary.csv`: the tables behind the report.
- `charts/*.png`: monthly revenue, orders, discount rate, channel mix, day-of-month pattern, product Pareto.

## 4. Tell the user

1. Data quality first. If `validation.csv` has a `high` finding (duplicate rows, unreadable dates), say how many rows, show the example row numbers, and say how it affects the totals. Duplicates are kept, so revenue may be double counted. Rows with unreadable dates are left out of every number. Offer to rerun once the file is fixed.
2. Then the headline: net revenue, orders, AOV for the period.
3. Then two or three observations the tables actually support: the biggest MoM moves, which channel carries the most revenue, how concentrated revenue is in top products, whether high-discount months bought orders or revenue. Quote the figures from `report.md`.
4. YoY only appears when the file holds the same month from the year before. If it is missing, say so in one line instead of estimating it.
5. Answer in the user's language. Money is shown in Rupiah as in the report.

## Limits

- There is no cost or margin data, so never claim profit or margin effects. Talk about revenue, orders and discount rate only.
- Negative amounts are kept and flagged because they may be returns. Ask the user if they should be excluded.
- Dates written month first (`12/05/2024` meaning 5 December) will be misread. If the dates in the report look shifted, ask the user about the format.
