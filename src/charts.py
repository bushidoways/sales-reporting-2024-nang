"""Compatibility shim: the code now lives in sales_report.py (one self-contained file for skill packaging)."""
from sales_report import (  # noqa: F401
    save_channel_mix,
    save_monthly_charts,
    save_payday_pattern,
    save_product_pareto,
)
