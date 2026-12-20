// Builds every numeric block of the DATA object embedded in index.html from the CSV rows.
// Presentation-only blocks (sections, palette, regulationEvents narrative) stay hand-written in index.html.
import {
  CHANNELS,
  type RawSaleRow,
  computeOverviewTotals,
  computeChannelScorecard,
  computeMonthlySeries,
  computePaydayWindows,
  computeCategoryStats,
  computeDiscountBands,
  computeScatterCohorts,
  computeOLS,
  computeParetoStats,
} from './analytics';

const COLORS: Record<string, [string, string]> = {
  'Website-Online': ['var(--violet)', 'var(--on-violet)'],
  Event: ['var(--vermilion)', 'var(--on-vermilion)'],
  Store: ['var(--magenta)', 'var(--on-magenta)'],
  'E-Commerce': ['var(--ink)', 'var(--paper)'],
};
const SHAPES = ['circle', 'square', 'triangle', 'diamond'];
const SERIES_KEYS = ['web', 'event', 'store', 'ecom'];

const r1 = (x: number) => Math.round(x * 10) / 10;
const r2 = (x: number) => Math.round(x * 100) / 100;
const sum = (rows: RawSaleRow[], f: (r: RawSaleRow) => number) => rows.reduce((s, r) => s + f(r), 0);
const lineDiscPct = (r: RawSaleRow) => (r.total > 0 ? (1 - r.grandTotal / r.total) * 100 : 0);

// Rounds percentages so they sum to exactly 100 while staying closest to the true values.
export function roundTo100(pcts: number[]): number[] {
  const floors = pcts.map(Math.floor);
  let left = 100 - floors.reduce((s, v) => s + v, 0);
  const order = pcts.map((p, i) => [p - floors[i], i]).sort((a, b) => b[0] - a[0]);
  for (const [, i] of order) if (left-- > 0) floors[i]++;
  return floors;
}

// index.html embeds the data as one line: `const DATA = {...};`
const DATA_START = 'const DATA = ';
function dataBounds(html: string): [number, number] {
  const start = html.indexOf(DATA_START);
  if (start < 0) throw new Error('const DATA not found in index.html');
  const from = start + DATA_START.length;
  return [from, html.indexOf(';\n', from)];
}
export function extractEmbeddedData(html: string): Record<string, unknown> {
  const [from, to] = dataBounds(html);
  return JSON.parse(html.slice(from, to));
}
export function replaceEmbeddedData(html: string, data: Record<string, unknown>): string {
  const [from, to] = dataBounds(html);
  return html.slice(0, from) + JSON.stringify(data) + html.slice(to);
}

// The hero waffle draws 500 boxes, 1 box = 3 order lines.
const LINES_PER_BOX = 3;
const box = (name: string, lines: number) => ({ name, count: Math.round(lines / LINES_PER_BOX), rawLines: lines });

export function buildDashboardData(rows: RawSaleRow[]) {
  const totals = computeOverviewTotals(rows);
  const channels = computeChannelScorecard(rows);
  const months = computeMonthlySeries(rows);
  const cats = computeCategoryStats(rows);
  const cohorts = computeScatterCohorts(rows, 3);
  const pareto = computeParetoStats(rows);
  const paydays = computePaydayWindows(rows);

  const band = (lo: number, hi: number) => rows.filter((r) => lineDiscPct(r) > lo && lineDiscPct(r) <= hi).length;
  const topCats = cats.slice(0, 3);
  const otherLines = rows.length - topCats.reduce((s, c) => s + c.lines, 0);

  // KPI strip filter: raw sums per channel ("Semua" = all) x month (index 0 = full year).
  const kpiCell = (subset: RawSaleRow[]) => {
    const t = computeOverviewTotals(subset);
    return { orders: t.orders, qty: t.qty, products: t.uniqueProducts, gross: t.gross, discount: t.discount, voucher: t.voucher, net: t.net };
  };
  const kpi = Object.fromEntries(
    ['Semua', ...CHANNELS].map((ch) => {
      const chRows = ch === 'Semua' ? rows : rows.filter((r) => r.channel === ch);
      return [ch, [chRows, ...months.map((m) => chRows.filter((r) => r.month === m.month))].map(kpiCell)];
    })
  );

  // "Anatomy of Rp 100 list price": net kept, markdown, voucher (voucher absorbs rounding).
  const anatomy = (subset: RawSaleRow[], label: string) => {
    const gross = sum(subset, (r) => r.total);
    const verified = Math.round((sum(subset, (r) => r.grandTotal) / gross) * 100);
    const estimated = Math.round((sum(subset, (r) => r.discount) / gross) * 100);
    return { verified, estimated, none: 100 - verified - estimated, label };
  };

  const productMap = new Map<string, RawSaleRow[]>();
  for (const r of rows) {
    const list = productMap.get(r.productName);
    if (list) list.push(r);
    else productMap.set(r.productName, [r]);
  }
  const markets = Array.from(productMap, ([product, pr]) => {
    const net = sum(pr, (r) => r.grandTotal);
    const gross = sum(pr, (r) => r.total);
    const qty = sum(pr, (r) => r.qty);
    const byCh = CHANNELS.map((ch) => sum(pr.filter((r) => r.channel === ch), (r) => r.grandTotal));
    return {
      net,
      row: {
        product,
        category: pr[0].category,
        channel: CHANNELS[byCh.indexOf(Math.max(...byCh))] as string,
        qty,
        netK: Math.round(net / 1000),
        grossK: Math.round(gross / 1000),
        discPct: gross > 0 ? r1((1 - net / gross) * 100) : 0,
        avgNetK: qty > 0 ? Math.round(net / qty / 1000) : 0,
        trend: [1, 2, 3, 4].map((q) =>
          Math.round(sum(pr.filter((r) => Math.ceil(r.month / 3) === q), (r) => r.grandTotal) / 1000)
        ),
      },
    };
  })
    .sort((a, b) => b.net - a.net)
    .slice(0, 30)
    .map((m) => m.row);

  return {
    heroMatrix: {
      total: Math.round(rows.length / LINES_PER_BOX),
      totalLines: rows.length,
      region: channels.map((c) => box(c.channel, c.lines)),
      assetSize: [
        box('Harga penuh (0%)', rows.filter((r) => lineDiscPct(r) <= 0.01).length),
        box('Diskon ringan (1–20%)', band(0.01, 20)),
        box('Diskon sedang (21–35%)', band(20, 35)),
        box('Diskon dalam (>35%)', band(35, Infinity)),
      ],
      role: [
        ...topCats.map((c) => box(c.category, c.lines)),
        box(`Kategori lain (${cats.length - topCats.length})`, otherLines),
      ],
    },
    sampleFunction: channels.map((c) => ({
      name: c.channel,
      value: Math.round(c.sharePct),
      exact: r1(c.sharePct),
      netM: r1(c.net / 1e6),
      color: COLORS[c.channel][0],
      text: COLORS[c.channel][1],
    })),
    sampleRegion: channels.map((c) => ({
      region: c.channel,
      n: c.orders,
      lines: c.lines,
      share: r1(c.sharePct),
      disc: r1(c.effectiveDiscountPct),
      aovK: Math.round(c.aov / 1000),
      netPerDay: r2(c.netPerActiveDay / 1e6),
      netM: r1(c.net / 1e6),
    })),
    // y2024 / y2026 are leftover template key names: avg list price and avg net price per unit (Rp rb).
    priorities: cats.map((c) => ({
      item: c.category,
      y2024: Math.round(c.avgListPrice / 1000),
      y2026: Math.round(c.avgNetPrice / 1000),
      discPct: Math.round(c.effectiveDiscountPct),
      netM: r1(c.net / 1e6),
    })),
    riskLimits: {
      maxAll: 75,
      labels: ['Awal (1–5)', 'Tengah (6–24)', 'Gajian (25–31)'],
      colors: ['var(--magenta)', 'var(--violet)', 'var(--vermilion)'],
      regions: Object.fromEntries(
        paydays.map((p) => [
          p.scope,
          {
            n: p.orders,
            lines: p.lines,
            medianDay: p.medianDay,
            values: p.lines > 0 ? roundTo100([p.earlyPct, p.midPct, p.paydayPct]) : [0, 0, 0],
          },
        ])
      ),
    },
    regulationLine: months.map((m) => ({
      year: m.month,
      label: m.label,
      value: r1(m.net / 1e6),
      disc: r1(m.effectiveDiscountPct),
      orders: m.orders,
      aovK: Math.round(m.aov / 1000),
    })),
    volume: {
      series: CHANNELS.map((ch, i) => ({ key: SERIES_KEYS[i], label: ch, color: COLORS[ch][0] })),
      years: months.map((m) => ({
        year: m.label,
        ...Object.fromEntries(CHANNELS.map((ch, i) => [SERIES_KEYS[i], r1(m.byChannel[ch] / 1e6)])),
        total: r1(m.net / 1e6),
        disc: r1(m.effectiveDiscountPct),
        orders: m.orders,
        // Flags the Q4 export gap: Store and E-Commerce both report zero.
        est: m.byChannel['Store'] === 0 && m.byChannel['E-Commerce'] === 0,
      })),
    },
    exposure: {
      cols: ['Q1', 'Q2', 'Q3', 'Q4', 'Setahun'],
      rows: cats.map((c) => ({
        sector: c.category,
        vals: [...c.discountByQuarter, Math.round(c.effectiveDiscountPct)],
        // Order lines behind each cell, so small samples can be flagged.
        n: [
          ...[1, 2, 3, 4].map((q) => rows.filter((r) => r.category === c.category && Math.ceil(r.month / 3) === q).length),
          c.lines,
        ],
      })),
    },
    waffle: {
      Semua: anatomy(rows, 'Semua'),
      ...Object.fromEntries(CHANNELS.map((ch) => [ch, anatomy(rows.filter((r) => r.channel === ch), ch)])),
    },
    likert: computeDiscountBands(rows).map((b, i) => ({ id: i + 1, text: b.channel, vals: b.bands })),
    pricing: {
      sectors: CHANNELS.map((ch, i) => ({ name: ch, color: COLORS[ch][0], shape: SHAPES[i] })),
      deals: cohorts.map((p) => ({
        id: p.id,
        month: p.monthLabel,
        sector: p.channel,
        score: p.discountPct,
        bps: p.aovK,
        orders: p.orders,
        lines: p.lines,
        netM: p.netM,
      })),
      ols: computeOLS(cohorts.map((p) => ({ x: p.discountPct, y: p.aovK }))),
      // Within-channel fits: the pooled slope is partly a channel-mix effect (Event = deep discount + small baskets).
      olsByChannel: CHANNELS.map((ch) => ({
        channel: ch,
        ...computeOLS(cohorts.filter((p) => p.channel === ch).map((p) => ({ x: p.discountPct, y: p.aovK }))),
      })),
    },
    kpi,
    outlookBars: {
      maxAll: 100,
      labels: ['Top 10 SKU', 'Top 50 SKU', `${Math.round(pareto.pctCatalogFor80Pct)}% Katalog`],
      colors: ['var(--vermilion)', 'var(--magenta)', 'var(--violet)'],
      values: [Math.round(pareto.top10SharePct), Math.round(pareto.top50SharePct), 80],
      exact: [r1(pareto.top10SharePct), r1(pareto.top50SharePct), 80],
      counts: [10, 50, pareto.productsFor80Pct],
      totalProducts: pareto.totalProducts,
    },
    markets,
    pareto,
    totals,
  };
}
