"""gripsim2.estimators - cell-level (replica x class) degradation inference from gateway-observed residuals.
Residual r = log(latency) - healthy_log_baseline(class, size) - static_replica_offset, from queue-free samples.
Estimators here are pure functions of decayed sufficient statistics (no engine, no latent state) so they can be
unit-tested and benchmarked on synthetic streams."""
import math


class Cells:
    """Time-decayed sufficient statistics per (replica, class) cell."""
    def __init__(self, R, K, tau):
        self.R, self.K, self.tau = R, K, tau; n = R * K
        self.W, self.M, self.T = [0.0] * n, [0.0] * n, [0.0] * n
    def add(self, i, k, r, now):
        j = i * self.K + k; w = self.W[j]
        if w > 0:
            f = math.exp(-(now - self.T[j]) / self.tau); self.W[j] = w * f + 1.0; self.M[j] = self.M[j] * f + r
        else: self.W[j] = 1.0; self.M[j] = r
        self.T[j] = now
    def snap(self, now):
        n = self.R * self.K; mean, W = [0.0] * n, [0.0] * n
        for j in range(n):
            w = self.W[j]
            if w > 0:
                W[j] = w * math.exp(-(now - self.T[j]) / self.tau); mean[j] = self.M[j] / w
        return mean, W


def wmedian(vals, wts):
    pairs = sorted(zip(vals, wts)); tot = sum(wts); acc = 0.0
    for v, w in pairs:
        acc += w
        if acc >= 0.5 * tot: return v
    return pairs[-1][0]


def infer(mean, W, R, K, s2, tg2, wmin, mode="hci", wcap=10.0):
    """Additive robust decomposition  mean_ik = beta_k (class-wide) + alpha_i (replica-wide) + gamma_ik (cell-specific).
    mode 'polish': Tukey-style median polish, raw cell deviations (no shrinkage, cells with W<wmin get gamma=0)
    mode 'hci'   : same backbone + empirical-Bayes shrinkage of gamma_ik with per-cell posterior variance
    Returns mh (predicted log multiplier per cell), var (posterior variance), beta, alpha, glob."""
    beta = [0.0] * K; alpha = [0.0] * R
    for k in range(K):                                           # class-wide effect: robust median across replicas (>=3 cells)
        v = [mean[i * K + k] for i in range(R) if W[i * K + k] >= wmin]
        if len(v) >= 3: beta[k] = wmedian(v, [min(W[i * K + k], wcap) for i in range(R) if W[i * K + k] >= wmin])
    for i in range(R):                                           # replica-wide effect: robust median across classes (>=3 cells)
        v = [mean[i * K + k] - beta[k] for k in range(K) if W[i * K + k] >= wmin]
        if len(v) >= 3: alpha[i] = wmedian(v, [min(W[i * K + k], wcap) for k in range(K) if W[i * K + k] >= wmin])
    mh = [0.0] * (R * K); var = [0.0] * (R * K)
    for i in range(R):
        for k in range(K):
            j = i * K + k; w = W[j]; base = beta[k] + alpha[i]
            if mode == "hci":
                if w > 1e-3:
                    v = s2[k] / w; sh = tg2 / (tg2 + v); mh[j] = base + sh * (mean[j] - base); var[j] = tg2 * v / (tg2 + v)
                else: mh[j] = base; var[j] = tg2
            else:
                if w >= wmin: mh[j] = mean[j]; var[j] = s2[k] / w
                else: mh[j] = base; var[j] = tg2
    allv = [mean[j] for j in range(R * K) if W[j] >= wmin]
    glob = wmedian(allv, [1.0] * len(allv)) if allv else 0.0
    return mh, var, beta, alpha, glob
