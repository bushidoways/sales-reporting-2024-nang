export interface RawSaleRow {
  date: string;
  month: number;
  monthKey: string;
  day: number;
  orderId: string;
  channel: string;
  sku: string;
  productName: string;
  category: string;
  size: string;
  qty: number;
  retail: number;
  total: number;
  currentPrice: number;
  discount: number;
  subTotal: number;
  voucher: number;
  grandTotal: number;
}

export interface ChannelMetric {
  channel: string;
  lines: number;
  orders: number;
  qty: number;
  activeDays: number;
  gross: number;
  discount: number;
  voucher: number;
  net: number;
  sharePct: number;
  effectiveDiscountPct: number;
  markdownPct: number;
  voucherPct: number;
  aov: number;
  netPerActiveDay: number;
  zeroNetLines: number;
}

export interface MonthlyMetric {
  month: number;
  label: string;
  gross: number;
  discount: number;
  voucher: number;
  net: number;
  orders: number;
  qty: number;
  effectiveDiscountPct: number;
  aov: number;
  byChannel: Record<string, number>;
}

export interface PaydayWindowSplit {
  scope: string;
  lines: number;
  orders: number;
  earlyPct: number;
  midPct: number;
  paydayPct: number;
  medianDay: number | null;
}

export interface CategoryMetric {
  category: string;
  lines: number;
  qty: number;
  gross: number;
  net: number;
  sharePct: number;
  effectiveDiscountPct: number;
  avgListPrice: number;
  avgNetPrice: number;
  discountByQuarter: [number, number, number, number];
  discountByChannel: Record<string, number | null>;
}

export interface DiscountBandRow {
  channel: string;
  bands: [number, number, number, number, number];
}

export interface ScatterPoint {
  id: number;
  month: number;
  monthLabel: string;
  channel: string;
  lines: number;
  orders: number;
  discountPct: number;
  aovK: number;
  netM: number;
}

export interface OLSResult {
  n: number;
  slope: number;
  intercept: number;
  r2: number;
}

export interface ParetoSummary {
  totalProducts: number;
  top10SharePct: number;
  top50SharePct: number;
  productsFor50Pct: number;
  productsFor80Pct: number;
  pctCatalogFor80Pct: number;
}

export const CHANNELS = ['Website-Online', 'Event', 'Store', 'E-Commerce'] as const;
export const MONTH_LABELS = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des'] as const;

export function parseCsvLine(line: string): string[] {
  const result: string[] = [];
  let current = '';
  let inQuotes = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        current += '"';
        i++;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === ',' && !inQuotes) {
      result.push(current);
      current = '';
    } else {
      current += ch;
    }
  }
  result.push(current);
  return result;
}

export function parseSalesCsv(csvText: string): RawSaleRow[] {
  const lines = csvText.trim().split(/\r?\n/);
  if (lines.length < 2) return [];
  const header = parseCsvLine(lines[0]).map((h) => h.trim());
  const idx = (name: string) => header.indexOf(name);

  return lines
    .slice(1)
    .filter((line) => line.trim().length > 0)
    .map((line) => {
      const cols = parseCsvLine(line);
      const get = (name: string) => (cols[idx(name)] ?? '').trim();
      const date = get('Date');
      const productName = get('Product Name');
      const parts = productName.split(/\s+/);
      const category = parts[1] || 'Other';
      return {
        date,
        month: Number(date.slice(5, 7)),
        monthKey: date.slice(0, 7),
        day: Number(get('day_of_month') || date.slice(8, 10)),
        orderId: get('Order#'),
        channel: get('Type'),
        sku: get('SKU'),
        productName,
        category,
        size: get('Size'),
        qty: Number(get('QTY')),
        retail: Number(get('Retail')),
        total: Number(get('Total')),
        currentPrice: Number(get('Current Price')),
        discount: Number(get('Discount')),
        subTotal: Number(get('Sub Total')),
        voucher: Number(get('Voucher')),
        grandTotal: Number(get('Grand Total')),
      };
    });
}

export function validateSalesArithmetic(rows: RawSaleRow[]): number {
  return rows.filter(
    (r) =>
      r.retail * r.qty !== r.total ||
      r.total - r.discount !== r.subTotal ||
      r.subTotal - r.voucher !== r.grandTotal
  ).length;
}

export function computeOverviewTotals(rows: RawSaleRow[]) {
  const gross = rows.reduce((s, r) => s + r.total, 0);
  const discount = rows.reduce((s, r) => s + r.discount, 0);
  const voucher = rows.reduce((s, r) => s + r.voucher, 0);
  const net = rows.reduce((s, r) => s + r.grandTotal, 0);
  const qty = rows.reduce((s, r) => s + r.qty, 0);
  const orders = new Set(rows.map((r) => r.orderId)).size;
  const uniqueProducts = new Set(rows.map((r) => r.productName)).size;
  const zeroNetRows = rows.filter((r) => r.grandTotal === 0);
  const missingSkuCount = rows.filter((r) => !r.sku).length;
  const missingSizeCount = rows.filter((r) => !r.size).length;

  return {
    lines: rows.length,
    orders,
    uniqueProducts,
    qty,
    gross,
    discount,
    voucher,
    net,
    effectiveDiscountPct: gross > 0 ? (1 - net / gross) * 100 : 0,
    markdownPct: gross > 0 ? (discount / gross) * 100 : 0,
    voucherPct: gross > 0 ? (voucher / gross) * 100 : 0,
    aov: orders > 0 ? net / orders : 0,
    zeroNetCount: zeroNetRows.length,
    zeroNetGross: zeroNetRows.reduce((s, r) => s + r.total, 0),
    missingSkuCount,
    missingSizeCount,
  };
}

export function computeChannelScorecard(rows: RawSaleRow[]): ChannelMetric[] {
  const totalNet = rows.reduce((s, r) => s + r.grandTotal, 0);
  return CHANNELS.map((channel) => {
    const subset = rows.filter((r) => r.channel === channel);
    const gross = subset.reduce((s, r) => s + r.total, 0);
    const discount = subset.reduce((s, r) => s + r.discount, 0);
    const voucher = subset.reduce((s, r) => s + r.voucher, 0);
    const net = subset.reduce((s, r) => s + r.grandTotal, 0);
    const qty = subset.reduce((s, r) => s + r.qty, 0);
    const orders = new Set(subset.map((r) => r.orderId)).size;
    const activeDays = new Set(subset.map((r) => r.date)).size;
    const zeroNetLines = subset.filter((r) => r.grandTotal === 0).length;

    return {
      channel,
      lines: subset.length,
      orders,
      qty,
      activeDays,
      gross,
      discount,
      voucher,
      net,
      sharePct: totalNet > 0 ? (net / totalNet) * 100 : 0,
      effectiveDiscountPct: gross > 0 ? (1 - net / gross) * 100 : 0,
      markdownPct: gross > 0 ? (discount / gross) * 100 : 0,
      voucherPct: gross > 0 ? (voucher / gross) * 100 : 0,
      aov: orders > 0 ? net / orders : 0,
      netPerActiveDay: activeDays > 0 ? net / activeDays : 0,
      zeroNetLines,
    };
  });
}

export function computeMonthlySeries(rows: RawSaleRow[]): MonthlyMetric[] {
  return MONTH_LABELS.map((label, idx) => {
    const month = idx + 1;
    const subset = rows.filter((r) => r.month === month);
    const gross = subset.reduce((s, r) => s + r.total, 0);
    const discount = subset.reduce((s, r) => s + r.discount, 0);
    const voucher = subset.reduce((s, r) => s + r.voucher, 0);
    const net = subset.reduce((s, r) => s + r.grandTotal, 0);
    const qty = subset.reduce((s, r) => s + r.qty, 0);
    const orders = new Set(subset.map((r) => r.orderId)).size;
    const byChannel: Record<string, number> = {};
    for (const ch of CHANNELS) {
      byChannel[ch] = subset
        .filter((r) => r.channel === ch)
        .reduce((s, r) => s + r.grandTotal, 0);
    }

    return {
      month,
      label,
      gross,
      discount,
      voucher,
      net,
      orders,
      qty,
      effectiveDiscountPct: gross > 0 ? (1 - net / gross) * 100 : 0,
      aov: orders > 0 ? net / orders : 0,
      byChannel,
    };
  });
}

export function computePaydayWindows(rows: RawSaleRow[]): PaydayWindowSplit[] {
  const scopes = ['Semua Channel', 'Non-Event', ...CHANNELS];
  const bucket = (day: number) => (day >= 25 ? 'payday' : day <= 5 ? 'early' : 'mid');

  return scopes.map((scope) => {
    const subset =
      scope === 'Semua Channel'
        ? rows
        : scope === 'Non-Event'
          ? rows.filter((r) => r.channel !== 'Event')
          : rows.filter((r) => r.channel === scope);
    const total = subset.reduce((s, r) => s + r.grandTotal, 0);
    const sums = { early: 0, mid: 0, payday: 0 };
    for (const r of subset) sums[bucket(r.day)] += r.grandTotal;
    const sortedDays = subset.map((r) => r.day).sort((a, b) => a - b);
    const medianDay =
      sortedDays.length > 0 ? sortedDays[Math.floor(sortedDays.length / 2)] : null;
    const orders = new Set(subset.map((r) => r.orderId)).size;

    return {
      scope,
      lines: subset.length,
      orders,
      earlyPct: total > 0 ? (sums.early / total) * 100 : 0,
      midPct: total > 0 ? (sums.mid / total) * 100 : 0,
      paydayPct: total > 0 ? (sums.payday / total) * 100 : 0,
      medianDay,
    };
  });
}

export function computeCategoryStats(rows: RawSaleRow[]): CategoryMetric[] {
  const totalNet = rows.reduce((s, r) => s + r.grandTotal, 0);
  const categories = Array.from(new Set(rows.map((r) => r.category)));

  return categories
    .map((category) => {
      const subset = rows.filter((r) => r.category === category);
      const gross = subset.reduce((s, r) => s + r.total, 0);
      const net = subset.reduce((s, r) => s + r.grandTotal, 0);
      const qty = subset.reduce((s, r) => s + r.qty, 0);
      const discountByQuarter = [1, 2, 3, 4].map((q) => {
        const qs = subset.filter((r) => Math.ceil(r.month / 3) === q);
        const qg = qs.reduce((s, r) => s + r.total, 0);
        const qn = qs.reduce((s, r) => s + r.grandTotal, 0);
        return qg > 0 ? Math.round((1 - qn / qg) * 100) : 0;
      }) as [number, number, number, number];
      const discountByChannel: Record<string, number | null> = {};
      for (const ch of CHANNELS) {
        const cs = subset.filter((r) => r.channel === ch);
        const cg = cs.reduce((s, r) => s + r.total, 0);
        const cn = cs.reduce((s, r) => s + r.grandTotal, 0);
        discountByChannel[ch] = cg > 0 ? Math.round((1 - cn / cg) * 100) : null;
      }
      return {
        category,
        lines: subset.length,
        qty,
        gross,
        net,
        sharePct: totalNet > 0 ? (net / totalNet) * 100 : 0,
        effectiveDiscountPct: gross > 0 ? (1 - net / gross) * 100 : 0,
        avgListPrice: qty > 0 ? gross / qty : 0,
        avgNetPrice: qty > 0 ? net / qty : 0,
        discountByQuarter,
        discountByChannel,
      };
    })
    .sort((a, b) => b.net - a.net);
}

export function computeDiscountBands(rows: RawSaleRow[]): DiscountBandRow[] {
  return CHANNELS.map((channel) => {
    const subset = rows.filter((r) => r.channel === channel);
    const counts = [0, 0, 0, 0, 0];
    for (const r of subset) {
      const d = r.total > 0 ? (1 - r.grandTotal / r.total) * 100 : 0;
      if (d <= 0.01) counts[0]++;
      else if (d <= 20) counts[1]++;
      else if (d <= 35) counts[2]++;
      else if (d <= 50) counts[3]++;
      else counts[4]++;
    }
    const total = subset.length || 1;
    const rawPcts = counts.map((c) => Math.round((c / total) * 100));
    const diff = 100 - rawPcts.reduce((s, v) => s + v, 0);
    const maxIdx = rawPcts.indexOf(Math.max(...rawPcts));
    rawPcts[maxIdx] += diff;
    return {
      channel,
      bands: rawPcts as [number, number, number, number, number],
    };
  });
}

export function computeScatterCohorts(rows: RawSaleRow[], minLines = 3): ScatterPoint[] {
  const pts: ScatterPoint[] = [];
  let id = 1;
  for (let m = 1; m <= 12; m++) {
    for (const ch of CHANNELS) {
      const subset = rows.filter((r) => r.month === m && r.channel === ch);
      if (subset.length < minLines) continue;
      const gross = subset.reduce((s, r) => s + r.total, 0);
      const net = subset.reduce((s, r) => s + r.grandTotal, 0);
      const orders = new Set(subset.map((r) => r.orderId)).size;
      pts.push({
        id: id++,
        month: m,
        monthLabel: MONTH_LABELS[m - 1],
        channel: ch,
        lines: subset.length,
        orders,
        discountPct: gross > 0 ? Number(((1 - net / gross) * 100).toFixed(1)) : 0,
        aovK: orders > 0 ? Math.round(net / orders / 1000) : 0,
        netM: Number((net / 1e6).toFixed(2)),
      });
    }
  }
  return pts;
}

export function computeOLS(points: Array<{ x: number; y: number }>): OLSResult {
  const n = points.length;
  if (n < 2) return { n, slope: 0, intercept: 0, r2: 0 };
  const meanX = points.reduce((s, p) => s + p.x, 0) / n;
  const meanY = points.reduce((s, p) => s + p.y, 0) / n;
  let num = 0;
  let den = 0;
  let ssTot = 0;
  for (const p of points) {
    num += (p.x - meanX) * (p.y - meanY);
    den += (p.x - meanX) ** 2;
    ssTot += (p.y - meanY) ** 2;
  }
  const slope = den > 0 ? num / den : 0;
  const intercept = meanY - slope * meanX;
  const ssRes = points.reduce((s, p) => s + (p.y - (intercept + slope * p.x)) ** 2, 0);
  const r2 = ssTot > 0 ? Math.max(0, 1 - ssRes / ssTot) : 0;
  return { n, slope, intercept, r2 };
}

export function computeParetoStats(rows: RawSaleRow[]): ParetoSummary {
  const totalNet = rows.reduce((s, r) => s + r.grandTotal, 0);
  const map = new Map<string, number>();
  for (const r of rows) {
    map.set(r.productName, (map.get(r.productName) ?? 0) + r.grandTotal);
  }
  const sorted = Array.from(map.values()).sort((a, b) => b - a);
  let cum = 0;
  let n50 = 0;
  let n80 = 0;
  for (let i = 0; i < sorted.length; i++) {
    cum += sorted[i];
    if (!n50 && cum / totalNet >= 0.5) n50 = i + 1;
    if (!n80 && cum / totalNet >= 0.8) n80 = i + 1;
  }
  const top10 = sorted.slice(0, 10).reduce((s, v) => s + v, 0);
  const top50 = sorted.slice(0, 50).reduce((s, v) => s + v, 0);

  return {
    totalProducts: sorted.length,
    top10SharePct: totalNet > 0 ? (top10 / totalNet) * 100 : 0,
    top50SharePct: totalNet > 0 ? (top50 / totalNet) * 100 : 0,
    productsFor50Pct: n50,
    productsFor80Pct: n80,
    pctCatalogFor80Pct: sorted.length > 0 ? (n80 / sorted.length) * 100 : 0,
  };
}

export function escapeCsvCell(val: string | number): string {
  const str = String(val);
  if (/[",\n\r]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}
