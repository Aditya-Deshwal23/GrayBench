"""EST-2b (refinement audit, exploratory; PREREG_AUDIT6_ADD1.md): candidate accusation rules under autocorrelated noise.
Reuses the receipt generator of est2.py (frozen estimator, simulator service-time model). Seeds 77000+.
Output: results/est2b_healthy.csv, results/est2b_detect.csv"""
import math, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import common6  # noqa: F401
import pandas as pd
from multiprocessing import Pool
from gripsim2.estimators import Cells, infer
from gripsim2.model import K, MIX0
from gripsim2.policies import S2
import est2

LTH = math.log(1.5); Z = 1.645
RULES = {"frozen": ("mu", 2, 0.0), "persist6": ("mu", 6, 0.0), "gamma2t": ("gamma", 2, 0.0), "floor2t": ("mu", 2, 0.02), "gamma_floor2t": ("gamma", 2, 0.02)}
CONDS = ["C0_iid", "C2c_cellcorr_0.30", "C3_podcorr_0.30", "C6_heavytail"]


def evaluate(cells, R, tick, fresh, st, counter):
    mean, W = cells.snap(tick); mh, var, beta, alpha, _ = infer(mean, W, R, K, S2, est2.TG2, est2.WMIN, "hci")
    for k in range(K):
        mu = [mh[i * K + k] for i in range(R)]; ga = [mh[i * K + k] - beta[k] - alpha[i] for i in range(R)]
        for rn, (kind, nt, floor) in RULES.items():
            col = mu if kind == "mu" else ga; peer = sorted(col)[R // 2]; s = st[rn]
            lb = [col[i] - peer - Z * math.sqrt(var[i * K + k] + floor) for i in range(R)]; nbad = sum(1 for v in lb if v > LTH)
            for i in range(R):
                j = i * K + k
                if lb[i] > LTH:
                    if fresh[j]: s["bad"][j] += 1
                else: s["bad"][j] = 0
                if s["bad"][j] >= nt:
                    counter(rn, i, k, nbad); s["bad"][j] = 0


def run_healthy(args):
    seed, cname, R, T, warm = args; cond = est2.COND[cname]; rng = random.Random(seed); sp = est2.speeds(R); cells = Cells(R, K, est2.TAU)
    st = {rn: dict(bad=[0] * (R * K), acc=0) for rn in RULES}; fresh = [False] * (R * K); tick = est2.TICK
    gen = est2.receipts(rng, R, sp, T, cond, cond.get("perpod", 40.0)); nxt = next(gen, None)
    while tick <= T:
        while nxt is not None and nxt[0] <= tick:
            t, b, k, r = nxt; cells.add(b, k, r, t); fresh[b * K + k] = True; nxt = next(gen, None)
        def cnt(rn, i, k, nbad, tick=tick):
            if tick >= warm and nbad < (R + 1) // 2: st[rn]["acc"] += 1
        evaluate(cells, R, tick, fresh, st, cnt); fresh = [False] * (R * K); tick += est2.TICK
    h = R * K * (T - warm) / 3.6e6
    return [dict(seed=seed, cond=cname, R=R, rule=rn, acc_guarded=st[rn]["acc"], healthy_cell_hours=h) for rn in RULES]


def receipts_podfault(rng, R, sp, T, perpod, f, t0):
    for (t, b, k, r) in est2.receipts(rng, R, sp, T, {}, perpod):
        yield (t, b, k, r + (math.log(f) if (b == 0 and t >= t0) else 0.0))   # whole pod 0 slower by f (all classes)


def run_detect(args):
    seed, kind, rate, f = args; R = 5; T = 120000.0; t0 = T / 2; rng = random.Random(seed); sp = est2.speeds(R); cells = Cells(R, K, est2.TAU)
    k1 = 1; perpod = rate / (MIX0[1] / sum(MIX0[:K]))
    gen = est2.receipts(rng, R, sp, T, {}, perpod, fault=(0, k1, f, t0)) if kind == "cell" else receipts_podfault(rng, R, sp, T, perpod, f, t0)
    st = {rn: dict(bad=[0] * (R * K)) for rn in RULES}; first = {rn: None for rn in RULES}; fresh = [False] * (R * K); tick = est2.TICK; nxt = next(gen, None)
    while tick <= T:
        while nxt is not None and nxt[0] <= tick:
            t, b, k, r = nxt; cells.add(b, k, r, t); fresh[b * K + k] = True; nxt = next(gen, None)
        def cnt(rn, i, k, nbad, tick=tick):
            if i == 0 and (kind == "pod" or k == k1) and tick >= t0 and first[rn] is None and nbad < (R + 1) // 2: first[rn] = tick - t0
        evaluate(cells, R, tick, fresh, st, cnt); fresh = [False] * (R * K); tick += est2.TICK
    return [dict(seed=seed, kind=kind, rate=rate, f=f, rule=rn, detected=first[rn] is not None and first[rn] <= 60000.0,
                 delay_s=first[rn] / 1000.0 if first[rn] is not None else float("nan")) for rn in RULES]


if __name__ == "__main__":
    procs = int(sys.argv[1]) if len(sys.argv) > 1 else 2; out = os.path.join(HERE, "results"); jobs = []; sd = 77000
    for c in CONDS:
        for R, reps in ((5, 20), (10, 12)):
            for _ in range(reps): jobs.append((sd, c, R, 600000.0, 30000.0)); sd += 1
    det = []; sd = 77900
    for rate in (0.5, 1.0, 2.0, 5.0):
        for f in (2.0, 3.0):
            for _ in range(25): det.append((sd, "cell", rate, f)); sd += 1
    for _ in range(25): det.append((sd, "pod", 2.0, 2.0)); sd += 1
    t0 = time.time(); rows = []; drows = []
    with Pool(procs) as p:
        for o in p.imap_unordered(run_healthy, jobs, chunksize=1): rows.extend(o)
        for o in p.imap_unordered(run_detect, det, chunksize=4): drows.extend(o)
    pd.DataFrame(rows).sort_values(["cond", "R", "seed", "rule"]).to_csv(os.path.join(out, "est2b_healthy.csv"), index=False)
    pd.DataFrame(drows).sort_values(["kind", "rate", "f", "seed", "rule"]).to_csv(os.path.join(out, "est2b_detect.csv"), index=False)
    print("done", len(rows), len(drows), round(time.time() - t0), "s")
