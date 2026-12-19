from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from io_utils import load_and_validate
from metrics import monthly_kpis, channel_mix, day_of_month_pattern, product_pareto
from charts import (
    save_monthly_charts,
    save_channel_mix,
    save_payday_pattern,
    save_product_pareto,
)

def _rp(x: float) -> str:
    return "Rp " + f"{x:,.0f}".replace(",", ".")


def _pct(x: float) -> str:
    return "n/a" if pd.isna(x) else f"{x:+.1%}"


def _table(header: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return "\n".join(lines + ["| " + " | ".join(str(v) for v in r) + " |" for r in rows])


def build_report(source, period, df, s, issues, mapping, m, c, prod, charts_dir) -> str:
    """Markdown summary the agent hands to the user; numbers only, narrative is the agent's job."""
    out = [f"# Sales report {period}", "",
           f"Source: `{Path(source).name}` ({len(df):,} lines analysed, "
           f"{df['Date'].min():%Y-%m-%d} to {df['Date'].max():%Y-%m-%d})", ""]
    if mapping:
        out += ["Columns mapped: " + ", ".join(f"`{a}` -> `{b}`" for a, b in mapping.items()), ""]
    out += ["## Data quality", ""]
    out += [_table(["Check", "Rows", "Severity", "Action", "Example rows"],
                   [[i["check"], i["rows"], i["severity"], i["action"], i["example_rows"]] for i in issues])
            if issues else "No issues found.", ""]
    out += ["## Headline", "",
            _table(["Net revenue", "Orders", "Units", "AOV"],
                   [[_rp(s.net_revenue), f"{int(s.orders):,}", f"{int(s.qty):,}", _rp(s.aov)]]), ""]
    has_yoy = m["yoy_revenue"].notna().any()
    head = ["Month", "Net revenue", "MoM", *(["YoY"] if has_yoy else []), "Orders", "AOV", "Discount rate"]
    rows = [[f"{r.Month:%Y-%m}", _rp(r.net_revenue), _pct(r.mom_revenue), *([_pct(r.yoy_revenue)] if has_yoy else []),
             r.orders, _rp(r.aov), "n/a" if pd.isna(r.effective_discount_rate) else f"{r.effective_discount_rate:.1%}"]
            for r in m.itertuples()]
    out += ["## Monthly", "", _table(head, rows), ""]
    if not has_yoy:
        out += ["YoY needs the same month from the previous year in the file; not available here.", ""]
    out += ["## Channel mix", "",
            _table(["Channel", "Net revenue", "Orders", "Share"],
                   [[r.Type, _rp(r.net_revenue), r.orders, f"{r.share:.1%}"] for r in c.itertuples()]), ""]
    n80 = int((prod["cum_share"] < 0.8).sum()) + 1
    out += ["## Top products", "",
            f"{n80} of {len(prod)} products make up 80% of net revenue.", "",
            _table(["Product", "Net revenue", "Share"],
                   [[r._1, _rp(r.net_revenue), f"{r.share:.1%}"] for r in prod.head(10).itertuples()]), ""]
    out += ["## Charts", ""] + [f"![{p.stem}](charts/{p.name})" for p in sorted(charts_dir.glob("*.png"))]
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate a sales export and build a KPI report.")
    parser.add_argument("--input", required=True, help="Path to CSV/XLSX sales data.")
    parser.add_argument("--out", default="reports", help="Output directory (default: reports).")
    parser.add_argument("--map", default="", help="Header overrides, e.g. 'Tgl Bayar=Date,No Resi=Order#'.")
    args = parser.parse_args()

    out_root = Path(args.out)
    charts_dir = out_root / "charts"
    out_root.mkdir(parents=True, exist_ok=True)
    charts_dir.mkdir(parents=True, exist_ok=True)

    manual = dict(pair.split("=", 1) for pair in args.map.split(",") if pair.strip())
    manual = {k.strip(): v.strip() for k, v in manual.items()}
    df, issues, mapping = load_and_validate(args.input, manual)
    years = sorted(df["Date"].dt.year.unique())
    period = str(years[0]) if len(years) == 1 else f"{years[0]}-{years[-1]}"

    m = monthly_kpis(df)
    c = channel_mix(df)
    dom = day_of_month_pattern(df)
    prod = product_pareto(df)

    # Save tables
    pd.DataFrame(issues, columns=["check", "rows", "severity", "action", "example_rows"]).to_csv(
        out_root / "validation.csv", index=False)
    m.to_csv(out_root / "monthly_kpis.csv", index=False)
    c.to_csv(out_root / "channel_mix.csv", index=False)
    dom.to_csv(out_root / "day_of_month_pattern.csv", index=False)
    prod.head(200).to_csv(out_root / "product_top200.csv", index=False)

    # Save charts
    save_monthly_charts(m, charts_dir, period)
    save_channel_mix(c, charts_dir, period)
    save_payday_pattern(dom, charts_dir, period)
    save_product_pareto(prod, charts_dir, period)

    # One-line summary for quick reference
    summary = pd.DataFrame([{
        "net_revenue": float(df["Grand Total"].sum()),
        "orders": int(df["Order#"].nunique()),
        "qty": int(df["QTY"].sum()),
        "aov": float(df["Grand Total"].sum() / max(df["Order#"].nunique(), 1)),
    }])
    summary.to_csv(out_root / "summary.csv", index=False)
    (out_root / "report.md").write_text(
        build_report(args.input, period, df, summary.iloc[0], issues, mapping, m, c, prod, charts_dir), encoding="utf-8")

    print("Done. Outputs written to:", out_root.resolve())

if __name__ == "__main__":
    main()
