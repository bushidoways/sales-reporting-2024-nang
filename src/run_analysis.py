"""Compatibility entry point: same CLI as src/sales_report.py, kept so older commands still work."""
from sales_report import build_report, main  # noqa: F401

if __name__ == "__main__":
    main()
