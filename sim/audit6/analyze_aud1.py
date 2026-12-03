"""Analysis of AUD-1 (implements PREREG_AUDIT6 metric definitions; paired log-ratio t-intervals over 12 seeds)."""
import os, math, numpy as np, pandas as pd
from scipy import stats
HERE = os.path.dirname(os.path.abspath(__file__)); R_ = os.path.join(HERE, "results")
d = pd.read_csv(os.path.join(R_, "aud1.csv")); d = d[d.status == "ok"]
M = ["np99_aff", "np99_post", "rec_s", "ttd_s", "false_excl_episodes", "max_excluded_frac", "fail_pct", "excl_on_pod0"]
means = d.groupby(["scenario", "arm"])[M].mean().round(3); means.to_csv(os.path.join(R_, "aud1_means.csv"))
def paired(scn, a, b, metric):
    x = d[(d.scenario == scn) & (d.arm == a)].set_index("seed")[metric]; y = d[(d.scenario == scn) & (d.arm == b)].set_index("seed")[metric]
    j = x.index.intersection(y.index); l = np.log(x[j].values / y[j].values); n = len(l); m = l.mean(); s = l.std(ddof=1); h = stats.t.ppf(0.975, n - 1) * s / math.sqrt(n)
    return dict(scenario=scn, a=a, b=b, metric=metric, pct=100 * (math.exp(m) - 1), lo=100 * (math.exp(m - h) - 1), hi=100 * (math.exp(m + h) - 1), n=n)
rows = []
for scn in d.scenario.unique():
    for b in ("peakpc", "lor", "c3cg_v1", "c3cg2_sh"):
        rows.append(paired(scn, "c3cg2_pg", b, "np99_aff"))
    rows.append(paired(scn, "cand_probe_hot", "c3cg2_pg", "np99_aff"))
for scn in ("recover_cool", "recover_hot"):
    for b in ("peakpc", "lor", "c3cg2_pg"):
        rows.append(paired(scn, "cand_probe_hot" if b == "c3cg2_pg" else "c3cg2_pg", b, "np99_post"))
e = pd.DataFrame(rows); e.to_csv(os.path.join(R_, "aud1_effects.csv"), index=False)
# restore-time comparison: same seeds, recover_hot vs recover_cool, per arm (paired difference in seconds)
rr = []
for arm in d.arm.unique():
    a = d[(d.scenario == "recover_hot") & (d.arm == arm)].set_index("seed").rec_s; b = d[(d.scenario == "recover_cool") & (d.arm == arm)].set_index("seed").rec_s
    j = a.index.intersection(b.index); diff = (a[j] - b[j]).dropna(); n = len(diff)
    h = stats.t.ppf(0.975, n - 1) * diff.std(ddof=1) / math.sqrt(n) if n > 1 else float("nan")
    rr.append(dict(arm=arm, rec_cool=b.mean(), rec_hot=a.mean(), missing_hot=int(a.isna().sum()), diff=diff.mean(), lo=diff.mean() - h, hi=diff.mean() + h, n=n))
pd.DataFrame(rr).round(2).to_csv(os.path.join(R_, "aud1_restore.csv"), index=False)
pd.set_option("display.width", 220)
print(means.to_string()); print(); print(e.round(1).to_string(index=False)); print(); print(pd.DataFrame(rr).round(2).to_string(index=False))
