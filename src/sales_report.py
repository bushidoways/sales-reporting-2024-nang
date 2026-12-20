"""sales-report skill: validate a sales export and build a monthly KPI report.

Single self-contained script (no imports from other files in this repo) so it can be
shipped as one file inside an agent-skill package, for example on Agensi, where each
bundled script is run on its own from a temporary file.

Usage:
    python sales_report.py --input <file.csv|file.xlsx> --out <folder> [--map "Src Header=Date,..."]
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless: agents run this without a display
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402


# ---------------------------------------------------------------- Loading and data-quality checks

REQUIRED_COLUMNS = ["Date", "Order#", "Product Name", "QTY", "Grand Total"]
# Optional columns get a neutral default so single-channel or no-voucher exports still run.
OPTIONAL_DEFAULTS = {"Type": "All", "Retail": 0, "Discount": 0, "Voucher": 0}

# Header variants seen in marketplace/POS exports (English + Indonesian), compared after _norm().
ALIASES = {
    "Date": ["date", "tanggal", "tgl", "order date", "tanggal pesanan", "tanggal transaksi", "created at"],
    "Order#": ["order#", "order", "order id", "order no", "no order", "no pesanan", "nomor pesanan", "invoice", "no invoice"],
    "Type": ["type", "channel", "sales channel", "saluran", "marketplace", "platform"],
    "Product Name": ["product name", "product", "produk", "nama produk", "item", "nama barang"],
    "QTY": ["qty", "quantity", "jumlah", "kuantitas", "jumlah produk"],
    "Retail": ["retail", "unit price", "list price", "harga", "harga satuan", "harga awal"],
    "Discount": ["discount", "diskon", "markdown", "potongan harga"],
    "Voucher": ["voucher", "kupon", "coupon", "voucher toko"],
    "Grand Total": ["grand total", "net total", "net revenue", "total bayar", "total pembayaran", "total pesanan"],
}

NUMERIC_COLUMNS = ["QTY", "Retail", "Discount", "Voucher", "Grand Total"]


def _norm(name: str) -> str:
    return re.sub(r"[\s_\-]+", " ", str(name)).strip().lower()


def map_columns(df: pd.DataFrame, manual: dict[str, str] | None = None) -> tuple[pd.DataFrame, dict[str, str]]:
    """Rename source headers to the standard names. Returns (df, {source: standard})."""
    manual = manual or {}
    unknown = [std for std in manual.values() if std not in ALIASES]
    if unknown:
        raise ValueError(f"Unknown target column(s) in --map: {unknown}. Valid: {list(ALIASES)}")

    rename = {src: std for src, std in manual.items() if src in df.columns}
    taken = set(rename.values())
    by_norm = {_norm(c): c for c in df.columns if c not in rename}
    for std, variants in ALIASES.items():
        if std in taken:
            continue
        for v in [std, *variants]:
            src = by_norm.get(_norm(v))
            if src is not None:
                rename[src] = std
                taken.add(std)
                break

    # Drop leftover columns that would collide with a standard name.
    collide = [c for c in df.columns if c in ALIASES and c not in rename]
    df = df.drop(columns=collide).rename(columns=rename)

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(
            f"Missing required columns: {missing}. Found: {[c for c in df.columns]}. "
            "Pass --map 'Your Header=Standard Name' to map them."
        )
    return df, {s: t for s, t in rename.items() if s != t}


def to_number(s: pd.Series) -> pd.Series:
    """Parse numbers, including 'Rp 1.250.000' and '1,250,000.50' strings. Unparseable -> NaN."""
    if pd.api.types.is_numeric_dtype(s):
        return s.astype(float)
    t = s.astype(str).str.replace(r"(?i)rp|idr|\s", "", regex=True)
    id_fmt = t.str.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?")  # 1.250.000,5
    t = t.where(~id_fmt, t.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    t = t.where(id_fmt, t.str.replace(",", "", regex=False))  # 1,250,000.5 or plain
    return pd.to_numeric(t, errors="coerce")


def parse_dates(s: pd.Series) -> pd.Series:
    """Parse dates; slash/dot dates like 05/12/2024 are read day-first (Indonesian exports)."""
    if pd.api.types.is_datetime64_any_dtype(s):
        return s
    # shortcut: one format decision per column, US month-first (MM/DD) exports get swapped, add a --month-first flag if a buyer needs it.
    day_first = s.astype(str).str.match(r"\d{1,2}[/.]\d{1,2}[/.]\d{2,4}").mean() > 0.5
    return pd.to_datetime(s, errors="coerce", dayfirst=day_first, format="mixed")


def _issue(check: str, mask: pd.Series, df: pd.DataFrame, severity: str, action: str) -> dict | None:
    n = int(mask.sum())
    if not n:
        return None
    rows = ", ".join(str(i + 2) for i in df.index[mask][:5])  # +2 = header row + 1-based, matches the spreadsheet
    return {"check": check, "rows": n, "severity": severity, "action": action, "example_rows": rows}


def load_and_validate(path: str, manual_map: dict[str, str] | None = None) -> tuple[pd.DataFrame, list[dict], dict[str, str]]:
    """Load CSV/XLSX, map headers, run data-quality checks.

    Returns (clean df, issues, column mapping). Rows with an unreadable date are excluded;
    every other issue is only flagged, because a negative line can be a legit return.
    """
    raw = pd.read_excel(path) if path.lower().endswith((".xlsx", ".xls")) else pd.read_csv(path)
    raw = raw.reset_index(drop=True)
    df, mapping = map_columns(raw, manual_map)
    df = df.copy()
    for col, default in OPTIONAL_DEFAULTS.items():
        if col not in df.columns:
            df[col] = default

    issues: list[dict] = []
    add = lambda i: i and issues.append(i)

    add(_issue("Exact duplicate rows", df.duplicated(keep="first"), df, "high",
               "kept; revenue may be double-counted, confirm with the source"))
    for c in REQUIRED_COLUMNS:
        add(_issue(f"Empty '{c}'", df[c].isna() | (df[c].astype(str).str.strip() == ""), df, "medium", "kept"))

    dates = parse_dates(df["Date"])
    bad_date = dates.isna()
    add(_issue("Unreadable date", bad_date, df, "high", "excluded from analysis"))
    add(_issue("Date in the future", dates > pd.Timestamp.today().normalize() + pd.Timedelta(days=1), df, "medium", "kept"))
    df["Date"] = dates

    for c in NUMERIC_COLUMNS:
        num = to_number(df[c])
        add(_issue(f"Non-numeric '{c}'", num.isna() & df[c].notna(), df, "medium", "treated as 0"))
        add(_issue(f"Negative '{c}'", num < 0, df, "low", "kept; check if these are returns"))
        df[c] = num.fillna(0)

    df = df[~bad_date]
    if df.empty:
        raise ValueError("No rows with a readable date. Check the Date column format.")
    df["QTY"] = df["QTY"].astype(int)
    return df, issues, mapping


def load_sales(path: str) -> pd.DataFrame:
    """Load sales data from CSV or Excel into a clean DataFrame."""
    return load_and_validate(path)[0]

# ---------------------------------------------------------------- Metrics

def monthly_kpis(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["Month"] = df["Date"].dt.to_period("M").dt.to_timestamp()
    df["list_value"] = df["Retail"] * df["QTY"]  # Retail is a unit price, Discount is per line

    out = (
        df.groupby("Month")
          .agg(
              net_revenue=("Grand Total", "sum"),
              orders=("Order#", "nunique"),
              qty=("QTY", "sum"),
              retail=("list_value", "sum"),
              discount=("Discount", "sum"),
              voucher=("Voucher", "sum"),
          )
          .reset_index()
    )
    out["aov"] = out["net_revenue"] / out["orders"].replace(0, np.nan)
    out["effective_discount_rate"] = (out["discount"] + out["voucher"]) / out["retail"].replace(0, np.nan)
    # Look up the exact earlier month so gaps in the data never compare non-adjacent months.
    rev = out.set_index("Month")["net_revenue"]
    for col, months in (("mom_revenue", 1), ("yoy_revenue", 12)):
        prev = out["Month"].map(lambda m: rev.get(m - pd.DateOffset(months=months), np.nan))
        out[col] = out["net_revenue"] / prev.replace(0, np.nan) - 1
    return out

def channel_mix(df: pd.DataFrame) -> pd.DataFrame:
    out = (
        df.groupby("Type")
          .agg(net_revenue=("Grand Total", "sum"), orders=("Order#", "nunique"))
          .reset_index()
    )
    out["share"] = out["net_revenue"] / out["net_revenue"].sum()
    return out.sort_values("net_revenue", ascending=False)

def day_of_month_pattern(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["day_of_month"] = df["Date"].dt.day
    return (
        df.groupby("day_of_month")
          .agg(net_revenue=("Grand Total", "sum"), orders=("Order#", "nunique"))
          .reset_index()
          .sort_values("day_of_month")
    )

def product_pareto(df: pd.DataFrame) -> pd.DataFrame:
    total = df["Grand Total"].sum()
    prod = (
        df.groupby("Product Name")
          .agg(net_revenue=("Grand Total", "sum"))
          .sort_values("net_revenue", ascending=False)
          .reset_index()
    )
    prod["share"] = prod["net_revenue"] / total if total else 0
    prod["cum_share"] = prod["share"].cumsum()
    return prod

# ---------------------------------------------------------------- Charts

def _ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)

def save_monthly_charts(monthly: pd.DataFrame, out_dir: str | Path, period: str = "2024") -> None:
    out_dir = Path(out_dir)
    _ensure_dir(out_dir)

    m = monthly.copy()
    months = pd.to_datetime(m["Month"])
    m["MonthLabel"] = months.dt.strftime("%b" if months.dt.year.nunique() == 1 else "%b %y")

    # Monthly net revenue
    plt.figure(figsize=(10, 4))
    plt.plot(m["MonthLabel"], m["net_revenue"])
    plt.xlabel(f"Month ({period})")
    plt.ylabel("Net Revenue (IDR)")
    plt.title(f"Monthly Net Revenue ({period})")
    plt.tight_layout()
    plt.savefig(out_dir / f"monthly_net_revenue_{period}.png", dpi=160)
    plt.close()

    # Monthly orders
    plt.figure(figsize=(10, 4))
    plt.plot(m["MonthLabel"], m["orders"])
    plt.xlabel(f"Month ({period})")
    plt.ylabel("Orders")
    plt.title(f"Monthly Orders ({period})")
    plt.tight_layout()
    plt.savefig(out_dir / f"monthly_orders_{period}.png", dpi=160)
    plt.close()

    # Discount rate
    plt.figure(figsize=(10, 4))
    plt.plot(m["MonthLabel"], m["effective_discount_rate"] * 100)
    plt.xlabel(f"Month ({period})")
    plt.ylabel("Effective Discount Rate (%)")
    plt.title(f"Effective Discount Rate by Month ({period})")
    plt.tight_layout()
    plt.savefig(out_dir / f"effective_discount_rate_{period}.png", dpi=160)
    plt.close()

def save_channel_mix(channel: pd.DataFrame, out_dir: str | Path, period: str = "2024") -> None:
    out_dir = Path(out_dir)
    _ensure_dir(out_dir)

    c = channel.copy()
    plt.figure(figsize=(10, 4))
    plt.bar(c["Type"], c["net_revenue"])
    plt.xlabel("Channel")
    plt.ylabel("Net Revenue (IDR)")
    plt.title(f"Channel Mix by Net Revenue ({period})")
    plt.xticks(rotation=20, ha="right")
    plt.tight_layout()
    plt.savefig(out_dir / f"channel_mix_net_revenue_{period}.png", dpi=160)
    plt.close()

def save_payday_pattern(dom: pd.DataFrame, out_dir: str | Path, period: str = "2024") -> None:
    out_dir = Path(out_dir)
    _ensure_dir(out_dir)

    plt.figure(figsize=(10, 4))
    plt.plot(dom["day_of_month"], dom["net_revenue"])
    plt.xlabel("Day of Month")
    plt.ylabel("Net Revenue (IDR)")
    plt.title(f"Day-of-Month Revenue Pattern ({period})")
    plt.tight_layout()
    plt.savefig(out_dir / f"payday_effect_day_of_month_{period}.png", dpi=160)
    plt.close()

def save_product_pareto(prod: pd.DataFrame, out_dir: str | Path, period: str = "2024") -> None:
    out_dir = Path(out_dir)
    _ensure_dir(out_dir)

    plt.figure(figsize=(10, 4))
    plt.plot(np.arange(1, len(prod) + 1), prod["cum_share"] * 100)
    plt.xlabel("Products ranked by revenue")
    plt.ylabel("Cumulative share of net revenue (%)")
    plt.title(f"Product Revenue Concentration (Pareto) — {period}")
    plt.tight_layout()
    plt.savefig(out_dir / f"product_pareto_cumulative_{period}.png", dpi=160)
    plt.close()

# ---------------------------------------------------------------- Report and CLI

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
