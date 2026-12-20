// Recomputes the numeric blocks of DATA in index.html from the CSV. Run: npm run sync-data
import { readFileSync, writeFileSync } from 'node:fs';
import { parseSalesCsv, validateSalesArithmetic } from '../src/analytics';
import { buildDashboardData, extractEmbeddedData, replaceEmbeddedData } from '../src/dashboardData';

const csvPath = process.argv[2] ?? '../data_sample/sample_sales_reporting_2024_anonymized.csv';
const rows = parseSalesCsv(readFileSync(csvPath, 'utf8'));
const broken = validateSalesArithmetic(rows);
if (rows.length === 0 || broken > 0) {
  console.error(`Stop: ${rows.length} baris terbaca, ${broken} baris aritmetika harganya tidak cocok.`);
  process.exit(1);
}

const html = readFileSync('index.html', 'utf8');
const merged = { ...extractEmbeddedData(html), ...buildDashboardData(rows) };
writeFileSync('index.html', replaceEmbeddedData(html, merged));
console.log(`DATA di index.html diperbarui dari ${csvPath} (${rows.length} baris).`);
console.log('Cek manual teks narasi (headline, regulationEvents) kalau angkanya berubah.');
