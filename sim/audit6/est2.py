"""EST-2 (refinement audit, exploratory): calibration of the FROZEN C3-CG2 accusation rule on healthy cells under
dependence, burstiness, non-stationarity, small real slowdowns, heavy tails and sparse evidence; plus a small detection
block for one candidate stricter rule. Estimator-only (no queueing, no routing feedback), like EST-1 in PREREG5.

Uses gripsim2.estimators.Cells/infer (frozen), the simulator's service-time model and calibration (base_ms, noise, mu_log,
AL0, S2). Seeds 75000+ (fresh; disjoint from every earlier set). Pre-registered in PREREG_AUDIT6.md before any run.
Output: results/est2_healthy.csv, results/est2_detect.csv
"""
import math, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import common6  # noqa: F401
import pandas as pd
from multiprocessing import Pool
from gripsim2.estimators import Cells, infer
from gripsim2.model import K, base_ms, noise, MIX0, SIZE_SIG, SPEED
from gripsim2.policies import mu_log, AL0, S2
import simx

TAU = 4000.0; TG2 = 0.36; TICK = 500.0; LTH = math.log(1.5); WMIN = 3.0
RULES = {"frozen_z1.645_2t": (1.645, 2), "cand_z2.326_2t": (2.326, 2)}
COND = {
    "C0_iid": {},
    "C1_bursty": {"burst": (5.0, 20000.0, 2000.0)},          # rate x5 in bursts; mean gap 20 s; mean length 2 s
    "C2a_cellcorr_0.05": {"cellou": (0.05, 2000.0)},          # per-cell OU noise in log space: sd, correlation time ms
    "C2b_cellcorr_0.15": {"cellou": (0.15, 2000.0)},
    "C2c_cellcorr_0.30": {"cellou": (0.30, 2000.0)},
    "C3_podcorr_0.30": {"podou": (0.30, 5000.0)},             # per-pod OU noise shared by all classes of the pod
    "C4a_offset_0.20": {"offset": 0.20},                      # pod 1, class 2 really 1.22x slower (below the 1.5x threshold)
    "C4b_offset_0.30": {"offset": 0.30},                      # 1.35x slower
    "C5_mixshift": {"mixshift": [0.5, 0.5, 3.0, 3.0, 1.0, 1.0]},   # class rates change at T/2
    "C6_heavytail": {"strag": (0.02, 8.0)},                   # extra 2 % stragglers x8
    "C7_lowrate": {"perpod": 4.0},                            # 4 req/s per pod (sparse cells)
}


def speeds(R):
    return list(SPEED) if R <= 5 else simx.ensure_pods(R)


def ou_step(x, sd, theta, dt, rng):
    if dt <= 0: return x
    a = math.exp(-dt / theta); return x * a + sd * math.sqrt(1.0 - a * a) * rng.gauss(0.0, 1.0)


def receipts(rng, R, sp, T, cond, perpod, fault=None):
    """Yield (t, pod, class, residual) in time order."""
    mix = [MIX0[k] for k in range(K)]; s = sum(mix); mix = [m / s for m in mix]
    ev = []
    burst = cond.get("burst")
    for b in range(R):
        for k in range(K):
            lam = perpod * mix[k] / 1000.0
            lam_max = lam * (burst[0] if burst else 1.0) * (max(cond["mixshift"][k], 1.0) if "mixshift" in cond else 1.0)
            t = rng.expovariate(lam_max)
            while t < T:
                ev.append((t, b, k)); t += rng.expovariate(lam_max)
    ev.sort()
    # burst schedule (shared by the whole fleet: a traffic burst)
    bwin = []
    if burst:
        t = rng.expovariate(1.0 / burst[1])
        while t < T:
            d = rng.expovariate(1.0 / burst[2]); bwin.append((t, t + d)); t += d + rng.expovariate(1.0 / burst[1])
    bi = 0; cell_x = {}; cell_t = {}; pod_x = {}; pod_t = {}
    for (t, b, k) in ev:
        # thinning to the target intensity
        mult = 1.0
        if "mixshift" in cond:
            m = cond["mixshift"][k] if t >= T / 2 else 1.0; mult *= m / max(cond["mixshift"][k], 1.0)
        if burst:
            while bi < len(bwin) and bwin[bi][1] < t: bi += 1
            inb = bi < len(bwin) and bwin[bi][0] <= t <= bwin[bi][1]
            mult *= 1.0 if inb else 1.0 / burst[0]
        if mult < 1.0 and rng.random() > mult: continue
        x = rng.lognormvariate(0, SIZE_SIG); S = base_ms(k, x) * sp[b] * noise(rng, k)
        if "strag" in cond and rng.random() < cond["strag"][0]: S *= cond["strag"][1]
        if "cellou" in cond:
            sd, th = cond["cellou"]; j = (b, k)
            cell_x[j] = ou_step(cell_x.get(j, rng.gauss(0.0, sd)), sd, th, t - cell_t.get(j, t), rng); cell_t[j] = t; S *= math.exp(cell_x[j])
        if "podou" in cond:
            sd, th = cond["podou"]
            pod_x[b] = ou_step(pod_x.get(b, rng.gauss(0.0, sd)), sd, th, t - pod_t.get(b, t), rng); pod_t[b] = t; S *= math.exp(pod_x[b])
        if "offset" in cond and b == 1 and k == 2: S *= math.exp(cond["offset"])
        if fault and b == fault[0] and k == fault[1] and t >= fault[3]: S *= fault[2]
        r = math.log(max(S, 0.5)) - mu_log(k, x) - AL0[b]; r = -1.2 if r < -1.2 else (2.5 if r > 2.5 else r)
        yield t, b, k, r


def run_healthy(args):
    seed, cname, R, T, warm = args; cond = COND[cname]; rng = random.Random(seed); sp = speeds(R)
    perpod = cond.get("perpod", 40.0); cells = Cells(R, K, TAU)
    st = {rn: dict(bad=[0] * (R * K), raw=0, guarded=0, off_raw=0) for rn in RULES}
    fresh = [False] * (R * K); tick = TICK; n = 0
    gen = receipts(rng, R, sp, T, cond, perpod); nxt = next(gen, None)
    while tick <= T:
        while nxt is not None and nxt[0] <= tick:
            t, b, k, r = nxt; cells.add(b, k, r, t); fresh[b * K + k] = True; n += 1; nxt = next(gen, None)
        mean, W = cells.snap(tick); mh, var, *_ = infer(mean, W, R, K, S2, TG2, WMIN, "hci")
        for k in range(K):
            col = [mh[i * K + k] for i in range(R)]; peer = sorted(col)[R // 2]
            for rn, (z, nt) in RULES.items():
                s = st[rn]; lb = [col[i] - peer - z * math.sqrt(var[i * K + k]) for i in range(R)]; nbad = sum(1 for v in lb if v > LTH)
                for i in range(R):
                    j = i * K + k
                    if lb[i] > LTH:
                        if fresh[j]: s["bad"][j] += 1
                    else: s["bad"][j] = 0
                    if s["bad"][j] >= nt:
                        if tick >= warm:
                            if "offset" in cond and i == 1 and k == 2: s["off_raw"] += 1
                            else:
                                s["raw"] += 1
                                if nbad < (R + 1) // 2: s["guarded"] += 1
                        s["bad"][j] = 0
        fresh = [False] * (R * K); tick += TICK
    hours = (T - warm) / 3.6e6; exp_cells = R * K - (1 if "offset" in cond else 0)
    return [dict(seed=seed, cond=cname, R=R, rule=rn, receipts=n, healthy_cell_hours=exp_cells * hours, acc_raw=st[rn]["raw"],
                 acc_guarded=st[rn]["guarded"], offset_cell_acc=st[rn]["off_raw"], offset_cell_hours=hours if "offset" in cond else 0.0)
            for rn in RULES]


def run_detect(args):
    seed, rate, f = args; R = 5; T = 120000.0; t0 = T / 2; rng = random.Random(seed); sp = speeds(R); cells = Cells(R, K, TAU)
    k = 1; mix1 = MIX0[1] / sum(MIX0[:K]); perpod = rate / mix1           # per-cell receipt rate `rate` for class 1
    st = {rn: dict(bad=[0] * R, first=None) for rn in RULES}; fresh = [False] * R; tick = TICK
    gen = receipts(rng, R, sp, T, {}, perpod, fault=(0, k, f, t0)); nxt = next(gen, None)
    while tick <= T:
        while nxt is not None and nxt[0] <= tick:
            t, b, kk, r = nxt; cells.add(b, kk, r, t)
            if kk == k: fresh[b] = True
            nxt = next(gen, None)
        mean, W = cells.snap(tick); mh, var, *_ = infer(mean, W, R, K, S2, TG2, WMIN, "hci")
        col = [mh[i * K + k] for i in range(R)]; peer = sorted(col)[R // 2]
        for rn, (z, nt) in RULES.items():
            s = st[rn]; lb0 = col[0] - peer - z * math.sqrt(var[k])
            if lb0 > LTH:
                if fresh[0]: s["bad"][0] += 1
            else: s["bad"][0] = 0
            if s["bad"][0] >= nt and tick >= t0 and s["first"] is None: s["first"] = tick - t0
        fresh = [False] * R; tick += TICK
    return [dict(seed=seed, rate=rate, f=f, rule=rn, detected=st[rn]["first"] is not None and st[rn]["first"] <= 60000.0,
                 delay_s=(st[rn]["first"] / 1000.0) if st[rn]["first"] is not None else float("nan")) for rn in RULES]


if __name__ == "__main__":
    procs = int(sys.argv[1]) if len(sys.argv) > 1 else 2; out = os.path.join(HERE, "results")
    jobs = []; sd = 75000
    for cname in COND:
        for R, reps in ((5, 20), (10, 12), (30, 6)):
            for _ in range(reps): jobs.append((sd, cname, R, 600000.0, 30000.0)); sd += 1
    det = []; sd = 75900
    for rate in (0.5, 1.0, 2.0, 5.0):
        for f in (2.0, 3.0):
            for _ in range(25): det.append((sd, rate, f)); sd += 1
    t0 = time.time(); rows = []; drows = []
    with Pool(procs) as p:
        for o in p.imap_unordered(run_healthy, jobs, chunksize=1): rows.extend(o)
        for o in p.imap_unordered(run_detect, det, chunksize=4): drows.extend(o)
    pd.DataFrame(rows).sort_values(["cond", "R", "seed", "rule"]).to_csv(os.path.join(out, "est2_healthy.csv"), index=False)
    pd.DataFrame(drows).sort_values(["rate", "f", "seed", "rule"]).to_csv(os.path.join(out, "est2_detect.csv"), index=False)
    print("done", len(rows), len(drows), round(time.time() - t0), "s")
