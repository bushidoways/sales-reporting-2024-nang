"""Compatibility shim: the code now lives in sales_report.py (one self-contained file for skill packaging)."""
from sales_report import (  # noqa: F401
    ALIASES,
    NUMERIC_COLUMNS,
    OPTIONAL_DEFAULTS,
    REQUIRED_COLUMNS,
    load_and_validate,
    load_sales,
    map_columns,
    parse_dates,
    to_number,
)
