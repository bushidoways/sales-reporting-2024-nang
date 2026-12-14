"""Draw the four case-study charts used in README.md from the dummy sample.

Usage: python scripts/case_study_charts.py data_sample/sample_sales_reporting_2024_anonymized.csv reports/charts
"""
import sys, pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from pathlib import Path
src, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE, GRAY, TXT, TXT2, GRID = "#257de0", "#f47230", "#9c9c9c", "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size":10,"axes.edgecolor":GRID,"axes.labelcolor":TXT2,"xtick.color":TXT2,"ytick.color":TXT2,
  "axes.spines.top":False,"axes.spines.right":False,"axes.titlecolor":TXT,"axes.titleweight":"bold","axes.titlelocation":"left","axes.titlesize":11})
df = pd.read_csv(src, parse_dates=["Date"]); df["M"]=df.Date.dt.month
mlab=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
def note(fig): fig.text(0.01,0.01,"Source: 1,500-line dummy sample, sales-reporting-2024-nang",fontsize=8,color=TXT2)

# 1. Monthly revenue & discount (two panels, shared x, no dual axis)
m=df.groupby("M").agg(net=("Grand Total","sum"),gross=("Total","sum"),orders=("Order#","nunique"))
m["disc"]=1-m.net/m.gross
fig,(a1,a2)=plt.subplots(2,1,figsize=(9,5.6),sharex=True,gridspec_kw={"hspace":0.35})
a1.bar(mlab,m.net/1e6,color=BLUE,width=0.6); a1.set_title("Net revenue by month (Rp million)")
a1.grid(axis="y",color=GRID); a1.set_axisbelow(True)
a2.plot(mlab,m.disc*100,color=ORANGE,lw=2,marker="o",ms=6); a2.set_title("Effective discount rate (% of gross price given away)")
a2.grid(axis="y",color=GRID); a2.set_ylim(0,55)
for i in [1,11]: a2.annotate(f"{m.disc.iloc[i]*100:.0f}%",(i,m.disc.iloc[i]*100),textcoords="offset points",xytext=(0,8),ha="center",color=TXT,fontsize=9)
a2.annotate(f"{m.disc.iloc[5]*100:.0f}%",(5,m.disc.iloc[5]*100),textcoords="offset points",xytext=(0,-16),ha="center",color=TXT,fontsize=9)
fig.suptitle("Deep-discount months moved far more orders than revenue",x=0.01,ha="left",fontsize=13,fontweight="bold",color=TXT)
note(fig); fig.subplots_adjust(top=0.86,bottom=0.1); fig.savefig(out/"01_revenue_vs_discount_by_month.png",dpi=160); plt.close()

# 2. Channel scorecard
c=df.groupby("Type").agg(net=("Grand Total","sum"),gross=("Total","sum"),orders=("Order#","nunique"))
c["share"]=c.net/c.net.sum(); c["disc"]=1-c.net/c.gross; c["aov"]=c.net/c.orders; c=c.sort_values("net")
fig,axs=plt.subplots(1,3,figsize=(10,3.6),sharey=True,gridspec_kw={"wspace":0.15})
for ax,col,title,fmt in [(axs[0],"share","Share of net revenue",lambda v:f"{v*100:.0f}%"),(axs[1],"disc","Effective discount rate",lambda v:f"{v*100:.0f}%"),(axs[2],"aov","Avg order value (Rp k)",lambda v:f"{v/1e3:.0f}k")]:
    colors=[ORANGE if t=="Event" else BLUE for t in c.index]
    ax.barh(c.index,c[col],color=colors,height=0.55); ax.set_title(title,fontsize=10); ax.set_xticks([])
    for spine in ["bottom","left"]: ax.spines[spine].set_visible(False)
    for i,v in enumerate(c[col]): ax.text(v,i,"  "+fmt(v),va="center",color=TXT,fontsize=9)
    ax.set_xlim(0,c[col].max()*1.35); ax.tick_params(left=False)
fig.suptitle("Events: a quarter of revenue at more than double the website's discount",x=0.01,ha="left",fontsize=13,fontweight="bold",color=TXT)
note(fig); fig.subplots_adjust(top=0.78,bottom=0.1,left=0.13); fig.savefig(out/"02_channel_scorecard.png",dpi=160); plt.close()

# 3. Payday window: revenue share vs calendar share, Event vs other channels
def win(x): return "Payday (25-31)" if x>=25 else ("Early (1-5)" if x<=5 else "Mid-month (6-24)")
df["win"]=df.Date.dt.day.map(win); order=["Early (1-5)","Mid-month (6-24)","Payday (25-31)"]
cal=pd.Series(pd.date_range("2024-01-01","2024-12-31").day).map(win).value_counts(normalize=True)[order]
ev=df[df.Type=="Event"].groupby("win")["Grand Total"].sum()[order]; ev=ev/ev.sum()
ot=df[df.Type!="Event"].groupby("win")["Grand Total"].sum()[order]; ot=ot/ot.sum()
x=np.arange(3); w=0.26
fig,ax=plt.subplots(figsize=(9,4.4))
for off,vals,col,lab in [(-w,cal,GRAY,"Share of calendar days"),(0,ot,BLUE,"Website, store, e-commerce"),(w,ev,ORANGE,"Events")]:
    ax.bar(x+off,vals*100,width=w-0.03,color=col,label=lab)
    for xi,v in zip(x+off,vals): ax.text(xi,v*100+1,f"{v*100:.0f}%",ha="center",color=TXT,fontsize=9)
ax.set_xticks(x,order); ax.set_ylabel("% of revenue (or days)"); ax.grid(axis="y",color=GRID); ax.set_axisbelow(True); ax.set_ylim(0,80)
ax.legend(frameon=False,loc="upper left",fontsize=9)
ax.set_title("The 'payday spike' is mostly the event calendar",fontsize=13,pad=12)
note(fig); fig.subplots_adjust(bottom=0.14,top=0.88); fig.savefig(out/"03_payday_window_event_vs_other.png",dpi=160); plt.close()

# 4. Pareto
p=df.groupby("Product Name")["Grand Total"].sum().sort_values(ascending=False); cs=(p.cumsum()/p.sum()).values
rank=np.arange(1,len(p)+1)/len(p)*100; n80=(cs<0.8).sum()+1; pct80=n80/len(p)*100
fig,ax=plt.subplots(figsize=(9,4.2))
ax.plot(rank,cs*100,color=BLUE,lw=2); ax.plot([0,100],[0,100],color=GRAY,lw=1,ls="--")
ax.scatter([pct80],[80],color=BLUE,s=40,zorder=3,edgecolor="white",linewidth=2)
ax.annotate(f"80% of revenue needs {pct80:.0f}% of products ({n80} of {len(p)})",(pct80,80),xytext=(4,90),color=TXT,fontsize=9,arrowprops=dict(arrowstyle="-",color=TXT2))
ax.text(80,72,"Even split",color=TXT2,fontsize=9)
ax.set_xlabel("Products, ranked by revenue (% of catalog)"); ax.set_ylabel("Cumulative % of net revenue"); ax.grid(color=GRID); ax.set_axisbelow(True)
ax.set_xlim(0,100); ax.set_ylim(0,102); ax.set_title("No hero products: revenue is spread across a long tail",fontsize=13,pad=12)
note(fig); fig.subplots_adjust(bottom=0.17,top=0.88); fig.savefig(out/"04_product_concentration.png",dpi=160); plt.close()
print("ok", n80, pct80)
