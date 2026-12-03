"""Statistics for PREREG5 (pure functions; no I/O except where noted).
Paired by seed. Effects: per-seed log ratio of a metric (arm / comparator), mean, Student-t 95 % interval with df = n - 1,
back-transformed to % change. Multiple comparisons: Holm-Bonferroni within each declared hypothesis family.
Worst-case regret: regret(a, s) = mean_s(a) / min_a' mean_s(a'); bootstrap over seeds (paired: the same resampled seeds
for every arm and scenario), 2 000 resamples, percentile interval."""
import math
import numpy as np, pandas as pd
from scipy import stats


def tci(x, level=0.95):
    x = np.asarray(x, float); n = len(x); m = float(x.mean()); sd = float(x.std(ddof=1)) if n > 1 else float("nan")
    h = stats.t.ppf(0.5 + level / 2, n - 1) * sd / math.sqrt(n) if n > 1 else float("nan")
    return m, m - h, m + h, sd


def paired(df, s, a, b, metric="np99_aff"):
    A = df[(df.scenario == s) & (df.arm == a)].set_index("seed")[metric]
    B = df[(df.scenario == s) & (df.arm == b)].set_index("seed")[metric]
    j = A.index.intersection(B.index); A, B = A[j].astype(float), B[j].astype(float)
    ok = (A > 0) & (B > 0) & A.notna() & B.notna(); lr = np.log(A[ok].values / B[ok].values)
    if len(lr) < 3: return None
    m, lo, hi, sd = tci(lr); t = m / (sd / math.sqrt(len(lr))) if sd > 0 else 0.0
    p = float(2 * stats.t.sf(abs(t), len(lr) - 1)); dz = m / sd if sd > 0 else 0.0
    return dict(pct=100 * (math.exp(m) - 1), lo=100 * (math.exp(lo) - 1), hi=100 * (math.exp(hi) - 1), wins=int((lr < 0).sum()), n=int(len(lr)),
                mean_log=m, sd_log=sd, p=p, dz=dz, a=a, b=b, scenario=s, metric=metric)


def noninf_p(r, margin_pct=5.0):
    """One-sided p for H0: true change >= +margin (non-inferiority), from the paired log-ratio t statistic."""
    lm = math.log(1 + margin_pct / 100.0); se = r["sd_log"] / math.sqrt(r["n"])
    return float(stats.t.cdf((r["mean_log"] - lm) / se, r["n"] - 1)) if se > 0 else (0.0 if r["mean_log"] < lm else 1.0)


def holm(pvals):
    """Holm-Bonferroni adjusted p-values (same order as input)."""
    p = np.asarray(pvals, float); n = len(p); order = np.argsort(p); adj = np.empty(n); run = 0.0
    for rank, i in enumerate(order):
        run = max(run, (n - rank) * p[i]); adj[i] = min(1.0, run)
    return adj


def means(df, arms, scens, metric="np99_aff"):
    d = df[df.arm.isin(arms) & df.scenario.isin(scens)]
    return d.groupby(["scenario", "arm"])[metric].mean().unstack().reindex(index=scens, columns=arms)


def regret_table(M):
    return M.div(M.min(axis=1), axis=0)


def boot_maxregret(df, arms, scens, metric="np99_aff", B=2000, seed=0):
    rng = np.random.default_rng(seed); piv = {s: df[(df.scenario == s) & df.arm.isin(arms)].pivot(index="seed", columns="arm", values=metric).reindex(columns=arms) for s in scens}
    seeds = sorted(set.intersection(*[set(p.index) for p in piv.values()])); out = []
    arr = {s: piv[s].loc[seeds].values for s in scens}; n = len(seeds)
    for _ in range(B):
        idx = rng.integers(0, n, n); mm = np.vstack([arr[s][idx].mean(axis=0) for s in scens])
        out.append((mm / mm.min(axis=1, keepdims=True)).max(axis=0))
    out = np.array(out)
    return {a: (float(np.percentile(out[:, i], 2.5)), float(np.percentile(out[:, i], 97.5))) for i, a in enumerate(arms)}, out


def seeds_needed(sd_log, effect_pct, alpha=0.05, power=0.8, k_tests=1):
    """Paired t approximation: n such that a true effect of effect_pct is detected two-sided at alpha/k with the given power."""
    d = abs(math.log(1 + effect_pct / 100.0)); a = alpha / k_tests
    if sd_log <= 0: return 2
    n = ((stats.norm.ppf(1 - a / 2) + stats.norm.ppf(power)) * sd_log / d) ** 2
    for _ in range(20):                                   # refine with t quantiles
        n = max(3.0, ((stats.t.ppf(1 - a / 2, max(2, n - 1)) + stats.t.ppf(power, max(2, n - 1))) * sd_log / d) ** 2)
    return int(math.ceil(n))
