import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
rows=[r for r in csv.DictReader((ROOT/"summary.csv").open()) if r["method"]=="three_state" and r["mask"]!="fallback-biased"]
x=[float(r["mask"]) for r in rows]
cov=[float(r["coverage_pct"]) for r in rows]
rec=[float(r["disruption_recall_pct"]) for r in rows]
font={"font.size":9,"font.family":"DejaVu Serif","pdf.fonttype":42}
plt.rcParams.update(font)
fig,ax=plt.subplots(figsize=(4.6,2.55))
ax.plot(x,cov,'o-',color='black',label="Definitive coverage",linewidth=1.6)
ax.plot(x,rec,'s--',color='0.36',label="Disruption recall",linewidth=1.6,markerfacecolor='white',markeredgecolor='black')
ax.set(xlabel="Nominal observation masking (%)",ylabel="Share (%)",ylim=(0,106),xlim=(-1,51),xticks=x,yticks=[0,20,40,60,80,100])
ax.spines[['right','top']].set_visible(False);ax.grid(axis="y",color="0.88",linewidth=.5)
ax.legend(loc="lower left",frameon=False)
fig.tight_layout(pad=.7)
fig.savefig(ROOT/"coverage.pdf",bbox_inches="tight")
