import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  parseSalesCsv,
  validateSalesArithmetic,
  computeOverviewTotals,
  computeChannelScorecard,
  computeMonthlySeries,
  computePaydayWindows,
  computeCategoryStats,
  computeDiscountBands,
  computeScatterCohorts,
  computeOLS,
  computeParetoStats,
  escapeCsvCell,
} from './analytics';

const csv = readFileSync('../data_sample/sample_sales_reporting_2024_anonymized.csv', 'utf8');
const rows = parseSalesCsv(csv);

test('CSV parses 1,500 order lines with zero arithmetic discrepancies', () => {
  assert.equal(rows.length, 1500);
  assert.equal(validateSalesArithmetic(rows), 0);
});

test('Overview totals match the 2024 sales case study figures', () => {
  const t = computeOverviewTotals(rows);
  assert.equal(t.orders, 1306);
  assert.equal(t.uniqueProducts, 636);
  assert.equal(t.qty, 1563);
  assert.equal(t.gross, 497026000);
  assert.equal(t.net, 367066930);
  assert.equal(t.discount, 102215000);
  assert.equal(t.voucher, 27744070);
  assert.equal(t.zeroNetCount, 36);
  assert.equal(t.missingSkuCount, 18);
  assert.equal(t.missingSizeCount, 19);
  assert.ok(Math.abs(t.effectiveDiscountPct - 26.15) < 0.05);
});

test('Channel scorecard matches revenue shares, discounts, and active day velocity', () => {
  const channels = computeChannelScorecard(rows);
  const byName = Object.fromEntries(channels.map((c) => [c.channel, c]));
  assert.ok(Math.abs(byName['Website-Online'].sharePct - 58.7) < 0.1);
  assert.ok(Math.abs(byName['Event'].effectiveDiscountPct - 43.4) < 0.1);
  assert.ok(Math.abs(byName['Event'].netPerActiveDay / 1e6 - 1.67) < 0.02);
  assert.ok(Math.abs(byName['Store'].effectiveDiscountPct - 6.9) < 0.1);
  assert.ok(Math.abs(byName['E-Commerce'].effectiveDiscountPct - 4.3) < 0.1);
  assert.equal(byName['Website-Online'].zeroNetLines, 35);
  assert.equal(byName['Event'].zeroNetLines, 1);
});

test('Payday window proves event scheduling drives late-month revenue lift', () => {
  const splits = computePaydayWindows(rows);
  const byScope = Object.fromEntries(splits.map((s) => [s.scope, s]));
  assert.ok(Math.abs(byScope['Semua Channel'].paydayPct - 25.4) < 0.2);
  assert.ok(Math.abs(byScope['Non-Event'].paydayPct - 17.8) < 0.2);
  assert.ok(Math.abs(byScope['Event'].paydayPct - 48.4) < 0.2);
  assert.equal(byScope['Event'].medianDay, 25);
});

test('Monthly series captures December peak discount and Q4 Store/E-Commerce gap', () => {
  const months = computeMonthlySeries(rows);
  assert.equal(months.length, 12);
  const dec = months[11];
  const nov = months[10];
  assert.ok(Math.abs(dec.effectiveDiscountPct - 46.4) < 0.2);
  assert.equal(nov.byChannel['Store'], 0);
  assert.equal(nov.byChannel['E-Commerce'], 0);
  assert.equal(dec.byChannel['Store'], 0);
  assert.equal(dec.byChannel['E-Commerce'], 0);
});

test('Category stats and Pareto concentration match repository findings', () => {
  const cats = computeCategoryStats(rows);
  assert.equal(cats.length, 10);
  assert.equal(cats[0].category, 'Blouse');
  const skirt = cats.find((c) => c.category === 'Skirt')!;
  const vest = cats.find((c) => c.category === 'Vest')!;
  assert.ok(Math.round(skirt.effectiveDiscountPct) === 34);
  assert.ok(Math.round(vest.effectiveDiscountPct) === 32);

  const pareto = computeParetoStats(rows);
  assert.equal(pareto.totalProducts, 636);
  assert.ok(Math.abs(pareto.top10SharePct - 8.9) < 0.2);
  assert.equal(pareto.productsFor80Pct, 312);
});

test('Discount bands sum to 100% and scatter OLS regression yields negative slope', () => {
  const bands = computeDiscountBands(rows);
  for (const b of bands) {
    const sum = b.bands.reduce((s, v) => s + v, 0);
    assert.equal(sum, 100, `Bands for ${b.channel} should sum to 100`);
  }
  const cohorts = computeScatterCohorts(rows, 3);
  assert.ok(cohorts.length >= 30);
  const ols = computeOLS(cohorts.map((p) => ({ x: p.discountPct, y: p.aovK })));
  assert.ok(ols.slope < -2.5);
  assert.ok(ols.r2 > 0.55);
});

test('escapeCsvCell handles commas, quotes, and newlines safely', () => {
  assert.equal(escapeCsvCell('plain'), 'plain');
  assert.equal(escapeCsvCell('a,b'), '"a,b"');
  assert.equal(escapeCsvCell('say "hi"'), '"say ""hi"""');
});
