"""Analysis of EST-2b (PREREG_AUDIT6_ADD1)."""
import os, pandas as pd
from scipy.stats import chi2
HERE = os.path.dirname(os.path.abspath(__file__)); R_ = os.path.join(HERE, "results")
def pci(x, e):
    lo = 0.0 if x == 0 else chi2.ppf(0.025, 2 * x) / 2; hi = chi2.ppf(0.975, 2 * (x + 1)) / 2; return lo / e, hi / e
h = pd.read_csv(os.path.join(R_, "est2b_healthy.csv")); rows = []
for (c, rule), g in h.groupby(["cond", "rule"]):
    e = g.healthy_cell_hours.sum(); x = int(g.acc_guarded.sum()); lo, hi = pci(x, e); rows.append(dict(cond=c, rule=rule, events=x, cell_hours=round(e, 1), rate=x / e, lo=lo, hi=hi))
s = pd.DataFrame(rows); s.to_csv(os.path.join(R_, "est2b_summary.csv"), index=False)
d = pd.read_csv(os.path.join(R_, "est2b_detect.csv"))
dd = d.groupby(["kind", "rule", "f", "rate"]).agg(p_detect_60s=("detected", "mean"), median_delay_s=("delay_s", "median")).reset_index()
dd.to_csv(os.path.join(R_, "est2b_detect_summary.csv"), index=False)
pd.set_option("display.width", 200)
print(s.pivot(index="rule", columns="cond", values="rate").round(4).to_string()); print()
print(dd.pivot_table(index=["kind", "f", "rate"], columns="rule", values="p_detect_60s").round(2).to_string()); print()
print(dd.pivot_table(index=["kind", "f", "rate"], columns="rule", values="median_delay_s").round(1).to_string())
