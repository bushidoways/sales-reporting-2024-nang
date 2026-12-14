"""Recompute every figure quoted in README_case_study.md from the dummy sample data.

Usage: python scripts/case_study_numbers.py data_sample/sample_sales_reporting_2024_anonymized.csv
"""
import sys
import pandas as pd

df = pd.read_csv(sys.argv[1], parse_dates=["Date"])
df["month"] = df["Date"].dt.month
df["dom"] = df["Date"].dt.day

# Discount in this file is line-level (Total - Sub Total), so gross = Total, not Retail.
assert (df["Total"] - df["Sub Total"] == df["Discount"]).all()

net, gross = df["Grand Total"].sum(), df["Total"].sum()
orders = df["Order#"].nunique()
print("== Snapshot")
print(f"net revenue      Rp {net:,.0f}")
print(f"gross (list)     Rp {gross:,.0f}")
print(f"orders           {orders:,}  units {df['QTY'].sum():,}  AOV Rp {net/orders:,.0f}")
print(f"effective disc   {1-net/gross:.1%}  (markdown {df['Discount'].sum()/gross:.1%}, voucher {df['Voucher'].sum()/gross:.1%})")

m = df.groupby("month").agg(net=("Grand Total", "sum"), gross=("Total", "sum"), orders=("Order#", "nunique"))
m["disc"] = 1 - m.net / m.gross
m["aov"] = m.net / m.orders
print("\n== Month\n", m.round(3).to_string())
hi, lo = m[m.disc >= 0.30], m[m.disc < 0.15]
print(f"high-disc months {hi.index.tolist()}: {hi.orders.mean():.0f} orders, Rp {hi.net.mean():,.0f}, AOV Rp {hi.aov.mean():,.0f}")
print(f"low-disc months  {lo.index.tolist()}: {lo.orders.mean():.0f} orders, Rp {lo.net.mean():,.0f}, AOV Rp {lo.aov.mean():,.0f}")
print("corr disc~orders", round(m.disc.corr(m.orders), 2), " disc~net", round(m.disc.corr(m.net), 2))

c = df.groupby("Type").agg(net=("Grand Total", "sum"), gross=("Total", "sum"),
                           orders=("Order#", "nunique"), days=("Date", "nunique"))
c["share"] = c.net / net
c["disc"] = 1 - c.net / c.gross
c["aov"] = c.net / c.orders
c["net_per_selling_day"] = c.net / c.days
print("\n== Channel\n", c.sort_values("net", ascending=False).round(3).to_string())

win = lambda d: "payday_25_31" if d >= 25 else ("early_1_5" if d <= 5 else "mid_6_24")
df["win"] = df["dom"].map(win)
cal = pd.Series(pd.date_range("2024-01-01", "2024-12-31").day).map(win).value_counts(normalize=True)
ev = df[df.Type == "Event"].groupby("win")["Grand Total"].sum()
ot = df[df.Type != "Event"].groupby("win")["Grand Total"].sum()
allw = df.groupby("win")["Grand Total"].sum()
print("\n== Day-of-month window (share)")
print(pd.DataFrame({"calendar": cal, "all": allw / allw.sum(), "non_event": ot / ot.sum(), "event": ev / ev.sum()}).round(3).to_string())

p = df.groupby("Product Name")["Grand Total"].sum().sort_values(ascending=False)
cs = p.cumsum() / p.sum()
n80 = int((cs < 0.8).sum() + 1)
print(f"\n== Products: {len(p)} products, top 10 = {p.head(10).sum()/p.sum():.1%}, 80% of revenue needs {n80} ({n80/len(p):.0%})")
df["category"] = df["Product Name"].str.split().str[1]
cat = df.groupby("category").agg(net=("Grand Total", "sum"), gross=("Total", "sum"))
cat["share"], cat["disc"] = cat.net / net, 1 - cat.net / cat.gross
print(cat.sort_values("net", ascending=False).round(3).to_string())

free = df[df["Grand Total"] == 0]
print(f"\n== Zero-revenue lines: {len(free)} ({len(free)/len(df):.1%} of lines), gross Rp {free.Total.sum():,.0f} ({free.Total.sum()/gross:.1%}), by channel {free.Type.value_counts().to_dict()}")
print("Store / E-Commerce revenue by month:", df[df.Type.isin(['Store','E-Commerce'])].groupby('month')['Grand Total'].sum().to_dict())
print("Missing SKU:", int(df.SKU.isna().sum()), "Missing Size:", int(df.Size.isna().sum()), "by channel", df[df.SKU.isna()].Type.value_counts().to_dict())
