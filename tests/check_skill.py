"""Self-check for the sales-report skill. Run: python tests/check_skill.py"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from io_utils import load_and_validate, to_number  # noqa: E402

SAMPLE = ROOT / "data_sample" / "sample_sales_reporting_2024_anonymized.csv"


def dirty_export(tmp: Path) -> Path:
    """Sample data dressed up like a messy Indonesian marketplace export, plus a 2023 copy for YoY."""
    d = pd.read_csv(SAMPLE).drop(columns=["Total", "Month", "day_of_month"])
    prev = d.copy()
    prev["Date"] = (pd.to_datetime(prev["Date"]) - pd.DateOffset(years=1)).dt.strftime("%Y-%m-%d")
    d = pd.concat([prev, d], ignore_index=True)
    d["Date"] = pd.to_datetime(d["Date"]).dt.strftime("%d/%m/%Y")
    d["Grand Total"] = d["Grand Total"].map(lambda v: "Rp " + f"{v:,.0f}".replace(",", "."))
    d.loc[5, "Date"] = "31/02/2024"            # impossible date
    d.loc[6, "QTY"] = -1                       # return line
    d.loc[7, "Grand Total"] = "gratis"         # non-numeric amount
    d = pd.concat([d, d.iloc[[10, 11]]], ignore_index=True)  # 2 duplicate rows
    d = d.rename(columns={"Date": "Tanggal", "Order#": "No Pesanan", "Type": "Channel",
                          "Product Name": "Nama Produk", "QTY": "Jumlah", "Grand Total": "Total Pembayaran"})
    p = tmp / "export_kotor.csv"
    d.to_csv(p, index=False)
    return p


def main() -> None:
    assert to_number(pd.Series(["Rp 1.250.000", "1,250,000.5", "750", "x"])).tolist()[:3] == [1250000, 1250000.5, 750]

    clean, issues, mapping = load_and_validate(str(SAMPLE))
    assert issues == [] and mapping == {} and len(clean) == 1500

    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        df, issues, mapping = load_and_validate(str(dirty_export(tmp)))
        found = {i["check"]: i["rows"] for i in issues}
        assert found == {"Exact duplicate rows": 2, "Unreadable date": 1, "Negative 'QTY'": 1,
                         "Non-numeric 'Grand Total'": 1}, found
        assert mapping["Tanggal"] == "Date" and mapping["Total Pembayaran"] == "Grand Total"
        assert len(df) == 3001  # 3000 + 2 duplicates - 1 unreadable date
        assert df["Date"].min() == pd.Timestamp("2023-01-02")  # read day first, not 1 Feb

        try:
            load_and_validate(str(dirty_export(tmp)), {"Nama Produk": "Produk"})
            raise AssertionError("bad --map target should fail")
        except ValueError:
            pass

        # The packaged script must run on its own (Agensi runs each bundled script alone from a temp
        # file), so copy it out of the repo first; also check the old entry point still works.
        alone = tmp / "alone"
        alone.mkdir()
        shutil.copy(ROOT / "src" / "sales_report.py", alone / "sales_report.py")
        out = tmp / "out"
        subprocess.run([sys.executable, str(alone / "sales_report.py"), "--input",
                        str(tmp / "export_kotor.csv"), "--out", str(out)], check=True, capture_output=True)
        subprocess.run([sys.executable, str(ROOT / "src" / "run_analysis.py"), "--input",
                        str(tmp / "export_kotor.csv"), "--out", str(tmp / "out_legacy")], check=True, capture_output=True)
        m = pd.read_csv(out / "monthly_kpis.csv", parse_dates=["Month"])
        dec = m[m["Month"] == "2024-12-01"].iloc[0]
        assert abs(dec["effective_discount_rate"] - 0.464) < 0.001, dec["effective_discount_rate"]
        assert m["yoy_revenue"].notna().sum() == 12
        report = (out / "report.md").read_text()
        assert "| YoY |" in report and "Exact duplicate rows" in report and "charts/" in report
        assert (out / "charts" / "monthly_net_revenue_2023-2024.png").exists()

    print("OK")


if __name__ == "__main__":
    main()
