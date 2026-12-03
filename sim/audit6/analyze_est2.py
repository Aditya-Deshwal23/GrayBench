"""Analysis of EST-2 (written after the PREREG_AUDIT6 stamp, before reading results; implements its metric definitions)."""
import os, sys, pandas as pd
from scipy.stats import chi2
HERE = os.path.dirname(os.path.abspath(__file__)); R_ = os.path.join(HERE, "results")
def pci(x, e):
    lo = 0.0 if x == 0 else chi2.ppf(0.025, 2 * x) / 2; hi = chi2.ppf(0.975, 2 * (x + 1)) / 2; return lo / e, hi / e
h = pd.read_csv(os.path.join(R_, "est2_healthy.csv")); rows = []
for (c, rule), g in h.groupby(["cond", "rule"]):
    e = g.healthy_cell_hours.sum()
    for kind in ("acc_raw", "acc_guarded"):
        x = int(g[kind].sum()); lo, hi = pci(x, e)
        rows.append(dict(cond=c, rule=rule, metric=kind, events=x, cell_hours=round(e, 1), rate=x / e, lo=lo, hi=hi))
    if g.offset_cell_hours.sum() > 0:
        x = int(g.offset_cell_acc.sum()); e2 = g.offset_cell_hours.sum(); lo, hi = pci(x, e2)
        rows.append(dict(cond=c, rule=rule, metric="offset_cell", events=x, cell_hours=round(e2, 2), rate=x / e2, lo=lo, hi=hi))
s = pd.DataFrame(rows); s.to_csv(os.path.join(R_, "est2_summary.csv"), index=False)
byR = h.groupby(["cond", "rule", "R"]).agg(events=("acc_guarded", "sum"), ch=("healthy_cell_hours", "sum")).reset_index(); byR["rate"] = byR.events / byR.ch
byR.to_csv(os.path.join(R_, "est2_by_R.csv"), index=False)
d = pd.read_csv(os.path.join(R_, "est2_detect.csv"))
dd = d.groupby(["rule", "f", "rate"]).agg(p_detect_60s=("detected", "mean"), median_delay_s=("delay_s", "median"), runs=("detected", "size")).reset_index()
dd.to_csv(os.path.join(R_, "est2_detect_summary.csv"), index=False)
pd.set_option("display.width", 200)
print(s[s.metric != "acc_raw"].round(4).to_string(index=False)); print(); print(dd.round(3).to_string(index=False))
