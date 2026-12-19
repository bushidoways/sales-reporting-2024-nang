from __future__ import annotations

import re

import pandas as pd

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
