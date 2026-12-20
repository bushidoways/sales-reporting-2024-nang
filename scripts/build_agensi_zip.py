"""Build the ZIP to upload to Agensi: SKILL.md + the one self-contained script, nothing else.

Run: python scripts/build_agensi_zip.py   ->   dist/sales-report-agensi.zip
"""
from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = {ROOT / "SKILL.md": "sales-report/SKILL.md",
         ROOT / "src" / "sales_report.py": "sales-report/sales_report.py"}


def main() -> None:
    script = ROOT / "src" / "sales_report.py"
    if script.stat().st_size > 20_000:
        print(f"Warning: {script.name} is {script.stat().st_size:,} bytes; Agensi suggests under 20 KB.")
    out = ROOT / "dist" / "sales-report-agensi.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for src, arc in FILES.items():
            z.write(src, arc)
    print("Wrote", out)


if __name__ == "__main__":
    main()
