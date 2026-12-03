"""EST-1: estimator and accusation-rule benchmark on synthetic receipt streams (no queueing; receipts = service durations).
Uses the FROZEN estimator (gripsim2.estimators.Cells/infer) and the simulator's service-time model and calibration, so residuals
have the same distribution the picker sees in the simulator (lognormal noise, size-model error, 0.5 % stragglers x5).
Measures, per accusation rule: false accusations per cell-hour with no fault, and detection probability / delay for a single-cell
slowdown factor f at per-cell receipt rate r. Seeds 74000+ (fresh). Output: results/estbench.csv"""
import math, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import common  # noqa: F401
import pandas as pd
from multiprocessing import Pool
from gripsim2.estimators import Cells, infer
from gripsim2.model import K, base_ms, noise, SPEED, SIZE_SIG
from gripsim2.policies import mu_log, AL0, S2

R = 5; TAU = 4000.0; TG2 = 0.36; TICK = 500.0; LTH = math.log(1.5)
RULES = {"v1_exact": (1.645, 3, False), "v1_I6fresh": (1.645, 3, True), "z2.326_3t": (2.326, 3, True), "bonf_z2.935_3t": (2.935, 3, True), "z1.645_1t": (1.645, 1, True), "z1.645_2t": (1.645, 2, True), "z1.645_6t": (1.645, 6, True)}


def run(args):
    seed, rate, f, k, T = args; rng = random.Random(seed); cells = Cells(R, K, TAU)
    # per-cell Poisson receipt streams at `rate` receipts/s for class k on every pod; other classes at a fixed background 2/s
    ev = []
    for b in range(R):
        for kk in range(K):
            lam = (rate if kk == k else 2.0) / 1000.0; t = rng.expovariate(lam)
            while t < T: ev.append((t, b, kk)); t += rng.expovariate(lam)
    ev.sort(); t0 = T / 2.0; state = {r: dict(bad=[0] * R, first=None, false=0, fresh=[False] * R) for r in RULES}; ei = 0; tick = TICK
    fresh = [False] * R
    while tick <= T:
        while ei < len(ev) and ev[ei][0] <= tick:
            t, b, kk = ev[ei]; ei += 1; x = rng.lognormvariate(0, SIZE_SIG); S = base_ms(kk, x) * SPEED[b] * noise(rng, kk)
            if b == 0 and kk == k and t >= t0: S *= f
            r = math.log(max(S, 0.5)) - mu_log(kk, x) - AL0[b]; r = -1.2 if r < -1.2 else (2.5 if r > 2.5 else r); cells.add(b, kk, r, t)
            if kk == k: fresh[b] = True
        mean, W = cells.snap(tick); mh, var, *_ = infer(mean, W, R, K, S2, TG2, 3.0, "hci")
        col = [mh[i * K + k] for i in range(R)]; peer = sorted(col)[R // 2]
        for name, (z, nt, fr) in RULES.items():
            st = state[name]
            for i in range(R):
                lb = col[i] - peer - z * math.sqrt(var[i * K + k])
                if lb > LTH and (fresh[i] or not fr): st["bad"][i] += 1
                elif lb <= LTH: st["bad"][i] = 0
                if st["bad"][i] >= nt:
                    if i == 0 and tick >= t0 and f > 1.0 and st["first"] is None: st["first"] = tick - t0
                    elif not (i == 0 and tick >= t0 and f > 1.0): st["false"] += 1
                    st["bad"][i] = 0
        fresh = [False] * R; tick += TICK
    out = []
    for name in RULES:
        st = state[name]; out.append(dict(seed=seed, rate=rate, f=f, k=k, rule=name, detected=st["first"] is not None, delay_s=(st["first"] / 1000.0) if st["first"] is not None else float("nan"),
                                          false_events=st["false"], cell_hours=(R * (T / 1000.0) / 3600.0) if f == 1.0 else ((R - 1) * (T / 2000.0) + R * (T / 2000.0)) / 3600.0))
    return out


if __name__ == "__main__":
    jobs = []; sd = 74000
    for rate in (0.25, 0.5, 1.0, 2.0, 5.0, 10.0):
        for f in (1.0, 1.25, 1.5, 2.0, 3.0, 8.0):
            for rep in range(40 if f == 1.0 else 25):
                jobs.append((sd, rate, f, 1, 120000.0)); sd += 1
    t0 = time.time(); rows = []
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 2) as p:
        for o in p.imap_unordered(run, jobs, chunksize=4): rows.extend(o)
    pd.DataFrame(rows).to_csv(os.path.join(HERE, "results", "estbench.csv"), index=False); print("done", len(rows), round(time.time() - t0), "s")
