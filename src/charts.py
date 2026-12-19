from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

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
