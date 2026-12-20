# Where Does the Discount Money Go? A 2024 Multi-Channel Retail Sales Case Study

> **TL;DR.** In this simulated 2024 dataset, the retailer gave away **26% of its list price** in markdowns and vouchers. The deepest-discount months moved **58% more orders but only 17% more revenue** than the quiet months. Pop-up events earn the most per selling day, yet they run at **more than double the website's discount**. And the "payday spike" everyone talks about turns out to be mostly the event calendar, not customer paydays.

![Revenue vs discount by month](reports/charts/01_revenue_vs_discount_by_month.png)

---

## 1. Business context

A fictional fashion retailer sells through four channels: its own **website**, **pop-up events/bazaars**, a **physical store**, and **third-party e-commerce marketplaces**. Every month the team reports revenue and orders, but the reports never answered the question management actually cared about:

**Is our discounting buying us growth, or just giving margin away?**

To answer it, I broke the question into four smaller ones:

1. When do we discount the most, and what do we get back for it?
2. Which channel earns its keep once discounts are taken into account?
3. Is the end-of-month "payday" lift real, and what drives it?
4. Do a few hero products carry the business, or is revenue spread thin?

## 2. Data

| | |
|---|---|
| **Source** | Dummy (simulated) line-level sales data for Jan to Dec 2024, built to mirror a typical multi-channel retail export |
| **Sample in this repo** | 1,500 order lines, 1,306 orders, 636 products, 4 channels |
| **Key fields** | Date, Order#, channel (`Type`), SKU, product, size, QTY, list price, markdown, voucher, net total |

**Cleaning and checks**

- Confirmed the price math holds on every row: `Total = Retail × QTY`, `Sub Total = Total − Discount`, `Grand Total = Sub Total − Voucher`.
- Found that `Discount` is a **line-level** amount, so discount rates are measured against `Total` (list price × quantity), not the unit `Retail` price. Using the unit price overstates the rate (December reads 50% instead of the true 46%).
- 18 lines have no SKU and 19 have no size, all from the store and marketplace channels. Kept them, since revenue is still valid.
- 36 lines (2.4%) have zero net revenue because a voucher covered the full price, worth Rp 13.0M of list price. Kept and flagged separately (see Insight 5).

> All numbers below are computed from the 1,500-line sample in `data_sample/`, so anyone can reproduce them. The data is dummy data, so the Rupiah figures are illustrative and describe no real company.

## 3. Approach

1. **KPI pack:** net revenue, orders, units, AOV, effective discount rate (`1 − net ÷ list`), by month and by channel.
2. **Discount response:** compared months with deep discounts (≥30%) against light-discount months (<15%).
3. **Channel economics:** revenue share, discount rate, AOV and revenue per active selling day.
4. **Calendar pattern:** split the month into early (1–5), mid (6–24) and payday (25–31) windows and compared each window's revenue share against its share of calendar days, with and without events.
5. **Product concentration:** Pareto curve of revenue across products and categories.

Tools: Python (pandas, matplotlib), Jupyter.

## 4. Key insights

### Insight 1: Deep discounts buy volume, not value

| | Deep-discount months (Jan, Feb, Dec) | Light-discount months (Apr, Jun, Aug, Sep) | Difference |
|---|---|---|---|
| Effective discount | 32–46% | 7–14% | |
| Avg orders / month | 156 | 99 | **+58%** |
| Avg net revenue / month | Rp 36.3M | Rp 30.9M | **+17%** |
| Avg order value | Rp 232k | Rp 313k | **−26%** |

December is the clearest case: Rp 63.1M of list price sold for Rp 33.8M, so almost **half the value was given away** for a month that still finished below July. Across the year, the monthly discount rate tracks orders closely (r = 0.68) but revenue only weakly (r = 0.33).

### Insight 2: Events are the busiest channel, and the most expensive one

![Channel scorecard](reports/charts/02_channel_scorecard.png)

| Channel | Revenue share | Discount rate | AOV | Net revenue per active day |
|---|---|---|---|---|
| Website | 59% | 20% | Rp 316k | Rp 0.80M |
| Events | 25% | **43%** | **Rp 204k** | **Rp 1.67M** |
| Store | 13% | 7% | Rp 334k | Rp 0.45M |
| Marketplace | 3% | 4% | Rp 390k | Rp 0.40M |

Events make twice as much per selling day as the website, but they do it with the smallest baskets and the deepest discounts. They behave like a **clearance engine**, which is fine as long as that is the plan.

### Insight 3: The "payday spike" is mostly the event calendar

![Payday window](reports/charts/03_payday_window_event_vs_other.png)

Days 25–31 make up 21% of the calendar and 25% of revenue, which looks like a payday effect. Split by channel, the story changes:

- **Website, store and marketplace** earn only **18%** of their revenue in that window, slightly *below* its share of days.
- **Events** earn **48%** of theirs there; the median event sale happens on the 25th.

So the late-month lift comes from *when events are scheduled*, not from customers spending their salary online. Payday campaigns on the website should be tested before they are assumed to work.

### Insight 4: No hero products, revenue is spread across a long tail

![Product concentration](reports/charts/04_product_concentration.png)

The top 10 products bring in only **8.9%** of revenue, and it takes **49% of the catalog (312 of 636 products)** to reach 80%. Blouses lead the categories at 15% of revenue; skirts (34%) and vests (32%) need the deepest discounts to sell.

### Insight 5: Two data questions worth raising

- **Fully-vouchered orders:** 35 website orders and 1 event order were paid entirely by voucher (Rp 13.0M of list price, 2.6% of the total). In a real business these could be giveaways, replacements or a voucher rule that is too generous, and I'd ask finance to confirm which.
- **Store and marketplace go silent in Nov–Dec.** Both channels show sales every month until October, then zero. In real data that would mean either a closure or a gap in the export, and it changes how Q4 should be read.

## 5. Recommendations

1. **Cap blanket discounts in peak months.** Test a lower ceiling (for example 30% instead of 46% in December) on part of the range and compare revenue, not just orders.
2. **Give events their own target.** Judge each event on net revenue after discount and on stock cleared, so "busy" is not mistaken for "profitable".
3. **Re-test website payday promos.** Run one month with and one without a late-month promotion before building the calendar around paydays.
4. **Manage the catalog by category, not by hero SKU.** With no dominant products, category-level buying and markdown rules (starting with skirts and vests) will move the needle more than chasing bestsellers.
5. **Close the two data gaps** (full-voucher orders, Q4 store/marketplace data) before the 2025 plan is built on these numbers.

## 6. What I'd do next

- Add **cost of goods** to move from revenue to **gross margin** per channel and per discount band.
- Measure **price elasticity** per category: how much extra volume each extra 10% of discount actually buys.
- Add a **customer ID** to separate new from returning buyers, and see whether events bring in new customers who later buy online.
- Turn the KPI pack into a refreshable **dashboard** (Looker Studio or Power BI) fed by the monthly export.

## 7. Repository structure and how to run

```
data_sample/   dummy sample data
src/           sales_report.py (the whole skill in one file) + thin modules for the notebook
tests/         self-check on a deliberately messy export
notebooks/     walkthrough notebook
reports/       generated tables and charts
dashboard/     interactive HTML dashboard (Vite + TypeScript), see dashboard/README.md
```

```bash
pip install -r requirements.txt
python src/sales_report.py --input data_sample/sample_sales_reporting_2024_anonymized.csv --out reports
```

The script also runs on other exports: it maps common English and Indonesian headers (`--map` for the rest), checks data quality first, and writes `report.md` and `validation.csv` next to the tables and charts. `SKILL.md` packages it as an agent skill. Self-check: `python tests/check_skill.py`.

## Tools

Python · pandas · NumPy · matplotlib · Jupyter

## About the data

All data in this repo is dummy data created for practice. It contains no real customer or company information.
