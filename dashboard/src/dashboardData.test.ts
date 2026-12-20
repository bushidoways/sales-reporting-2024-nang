import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { parseSalesCsv } from './analytics';
import { buildDashboardData, extractEmbeddedData, roundTo100 } from './dashboardData';

const rows = parseSalesCsv(readFileSync('../data_sample/sample_sales_reporting_2024_anonymized.csv', 'utf8'));
const embedded = extractEmbeddedData(readFileSync('index.html', 'utf8'));

test('every numeric block in index.html matches what analytics.ts computes from the CSV', () => {
  const built = buildDashboardData(rows);
  for (const [key, value] of Object.entries(built)) {
    assert.deepStrictEqual(embedded[key], value, `DATA.${key} out of date: run npm run sync-data`);
  }
});

test('KPI filter cube, heatmap n and per-channel OLS are internally consistent', () => {
  const d = buildDashboardData(rows);
  assert.equal(d.kpi['Semua'][0].net, d.totals.net);
  assert.equal(d.kpi['Semua'][0].orders, d.totals.orders);
  const monthNet = d.kpi['Semua'].slice(1).reduce((s, k) => s + k.net, 0);
  assert.equal(monthNet, d.totals.net);
  assert.equal(d.kpi['Store'][11].orders, 0); // Q4 export gap
  for (const r of d.exposure.rows) assert.equal(r.n.slice(0, 4).reduce((s, v) => s + v, 0), r.n[4]);
  assert.equal(d.pricing.olsByChannel.reduce((s, o) => s + o.n, 0), d.pricing.ols.n);
});

test('roundTo100 sums to 100 and stays within 1 point of the true values', () => {
  const pcts = [11.4, 63.2, 25.4];
  const out = roundTo100(pcts);
  assert.equal(out.reduce((s, v) => s + v, 0), 100);
  out.forEach((v, i) => assert.ok(Math.abs(v - pcts[i]) < 1));
});
