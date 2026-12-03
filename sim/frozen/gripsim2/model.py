"""gripsim2.model - class-structured workload model for a multi-tenant SaaS API behind a gateway.
ALL NUMBERS ARE STYLISED ASSUMPTIONS, NOT MEASUREMENTS. Units: milliseconds.
A replica can be degraded for ONE request class (a 'cell' fault) while looking healthy overall."""
import math, os, pickle, random
import numpy as np

# name, mix, mean service ms, size exponent, noise sigma, SLO ms, resource usage (cpu, db, cache, ext)
CLASSES = [
 ("read_hot", .38,  12., 0.0, .25,  100., (.30, .10, .60, .00)),
 ("list",     .24,  35., 0.5, .30,  250., (.30, .60, .10, .00)),
 ("search",   .12,  70., 0.3, .30,  400., (.70, .00, .30, .00)),
 ("write",    .14,  28., 0.2, .30,  200., (.25, .75, .00, .00)),
 ("complex",  .10, 140., 0.6, .35,  800., (.45, .50, .05, .00)),
 ("export",   .02, 260., 0.7, .35, 1500., (.20, .40, .00, .40)),
]
NEWC = ("newcls", .0, 120., 0.3, .30, 600., (.50, .30, .20, .00))     # a class the controller has never calibrated
ALLC = CLASSES + [NEWC]
K, KA = len(CLASSES), len(ALLC)
NAMES = [c[0] for c in ALLC]; MIX0 = [c[1] for c in ALLC]; MEAN = [c[2] for c in ALLC]; EXPO = [c[3] for c in ALLC]
SIG = [c[4] for c in ALLC]; SLO = [c[5] for c in ALLC]; USE = [c[6] for c in ALLC]
SIZE_SIG, STRAG_P, STRAG_X = 0.5, 0.005, 5.0
R_DEF, C_DEF = 5, 4
SPEED = (1.0, 0.97, 1.03, 1.06, 0.94)
GMEAN = sum(c[1] * c[2] for c in CLASSES) * (1 + STRAG_P * (STRAG_X - 1))      # healthy mean service (ms)


def base_ms(k, x):
    return MEAN[k] * x ** EXPO[k] / math.exp(0.5 * SIZE_SIG ** 2 * EXPO[k] ** 2)


def noise(rng, k):
    n = math.exp(rng.gauss(-0.5 * SIG[k] ** 2, SIG[k]))
    return n * (STRAG_X if rng.random() < STRAG_P else 1.0)


_PATH = os.path.join(os.path.dirname(__file__), "cal.pkl")


def calibrate(seed=11, n=6000):
    """Healthy-baseline calibration (offline benchmark campaign): per-class log-linear cost model in request size,
    robust residual scale, and per-replica static speed offsets. Learned from a SEPARATE healthy sample."""
    if os.path.exists(_PATH): return pickle.load(open(_PATH, "rb"))
    rng = random.Random(seed); a, b, s2 = [0.0] * K, [0.0] * K, [0.0] * K; byrep = [[] for _ in range(R_DEF)]
    for k in range(K):
        X, Y, Rp = [], [], []
        for _ in range(n):
            i = rng.randrange(R_DEF); x = rng.lognormvariate(0, SIZE_SIG)
            X.append(math.log(x)); Y.append(math.log(base_ms(k, x) * SPEED[i] * noise(rng, k))); Rp.append(i)
        X, Y, Rp = np.array(X), np.array(Y), np.array(Rp); A = np.vstack([np.ones_like(X), X]).T
        keep = np.ones(len(X), bool); coef = np.zeros(2)
        for _ in range(4):
            coef = np.linalg.lstsq(A[keep], Y[keep], rcond=None)[0]; r = Y - A @ coef
            med = np.median(r); mad = 1.4826 * np.median(np.abs(r - med)); keep = np.abs(r - med) < 3 * mad
        a[k], b[k] = coef; s2[k] = (1.25 * mad) ** 2
        for i in range(R_DEF): byrep[i].extend(r[(Rp == i) & keep])
    out = dict(a=a, b=b, s2=s2, alpha0=[float(np.mean(v)) for v in byrep])
    pickle.dump(out, open(_PATH, "wb")); return out
