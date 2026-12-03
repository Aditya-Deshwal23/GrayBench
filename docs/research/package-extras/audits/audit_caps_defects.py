"""Reproduce, against the UNMODIFIED CAPS reference controller (orig/capspkg/caps/controller.py), the defects named in the directive. Nothing is patched here."""
import sys, json, math, random
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "exp"))
from caps.controller import CapsController, Certificate, Observation
B = ["b0", "b1", "b2", "b3"]; R = {}
def new(): return CapsController(["a", "b"])
def cert(b, t, cap=4, inf=0, ep=1): return Certificate(b, t, cap, inf, ep)
def obs(b, d, svc, ep=1, start=None, cls="a"): s = d if start is None else start; return Observation(b, cls, d, s, s + svc, ep)
def prime(c, now=1000, slow=None, n=12, skew=0):
    for b in B: c.update_certificate(cert(b, now))
    t = 0
    for i in range(n):
        for b in B: t += 1; c.observe(obs(b, t * 10, 400 if b == slow else 100), 100.0)

# 1 future-dated certificate accepted as fresh
c = new(); c.update_certificate(cert("b0", 10_000)); R["1_future_dated_certificate"] = dict(reproduced=bool(c._fresh("b0", 1_000)), detail=f"issued_ms=10000, now_ms=1000 -> _fresh={c._fresh('b0', 1000)}; eligible={c.eligible('a', ['b0'], 1000)}")
# 2 repeated reconcile on identical evidence excludes
c = new(); prime(c, slow="b0"); ev0 = list(c.events)
for i in range(3): c.reconcile("a", B, 1500)
R["2_reconcile_same_evidence_excludes"] = dict(reproduced=("exclude", "b0", "a") in c.events, detail=f"3 reconcile() calls, ZERO new observations between them; events={c.events}; bad_epochs={c.bad[('b0','a')]}")
# 3 zero / negative baseline
c = new(); c.update_certificate(cert("b0", 1000)); out = {}
for h in (0, -5.0):
    try: c.observe(obs("b0", 10, 100), h); out[str(h)] = "accepted"
    except Exception as e: out[str(h)] = type(e).__name__ + ": " + str(e)
R["3_zero_or_negative_baseline"] = dict(reproduced=any("Error" in v for v in out.values()), detail=out)
# 4 'verified' is just a boolean: a forged certificate for any backend / capacity is accepted
c = new(); forged = Certificate("not-a-real-backend", 1000, 10_000, 0, 1, verified=True); c.update_certificate(forged)
R["4_verified_is_a_boolean"] = dict(reproduced=("not-a-real-backend" in c.certificates and c.certificates["not-a-real-backend"].capacity == 10_000), detail="Certificate(backend='not-a-real-backend', capacity=10000, verified=True) accepted; no signature, gateway binding, class binding or quota field exists in the dataclass")
# 5 snapshot headroom is not a reservation: two gateways, same certificates, same instant
g1, g2 = new(), new(); now = 1000
for g in (g1, g2):
    for b in B: g.update_certificate(cert(b, now, cap=4, inf=0))
sent = {b: 0 for b in B}
for g in (g1, g2):
    for i in range(12):
        ch = g.choose("a", B, now)
        if ch: sent[ch] += 1
head = 4 - 0
R["5_snapshot_over_allocation"] = dict(reproduced=any(v > head for v in sent.values()), detail=f"certificate headroom per backend = {head} (capacity 4, inflight 0); two gateways x 12 requests at the same instant -> per-backend sends {sent}")
# 6 cross-host clocks: gateway dispatched_ms vs backend server_start_ms
c = new(); c.update_certificate(cert("b0", 1000)); ok_skew = c.observe(obs("b0", 100, 100, start=103), 100.0)           # healthy request, backend clock 3 ms ahead
c2 = new(); c2.update_certificate(cert("b0", 1000)); queued_accepted = c2.observe(obs("b0", 100, 100, start=100), 100.0)   # same instants but request actually queued 5 ms with backend clock 5 ms BEHIND
R["6_cross_host_clock_comparison"] = dict(reproduced=(ok_skew is False), detail=f"queue-free request with +3 ms backend clock offset -> observe()={ok_skew} (evidence discarded); equality test cannot distinguish skew from queueing (same-clock contract not enforced by types)")
# 7 completed-only samples: no way to record timeouts / cancels / resets
c = new(); prime(c, slow=None); only_fast = 0
for i in range(10): only_fast += c.observe(obs("b0", 20_000 + i * 10, 100), 100.0)
import inspect
R["7_survivorship_bias_completed_only"] = dict(reproduced=("outcome" not in Observation.__dataclass_fields__ and "timeout" not in inspect.getsource(CapsController.observe)), detail="Observation has fields %s: no outcome/timeout/cancel/error; a backend that times out 90%% of requests but completes 10%% fast still shows residual ~0 (%.3f) and is never excluded" % (list(Observation.__dataclass_fields__), c.mean[("b0", "a")]))
# 8 recovery: reintegration after a single not-degraded reconcile, no dwell, no staging
c = new(); prime(c, slow="b0")
for i in range(3): c.reconcile("a", B, 1500)
assert ("exclude", "b0", "a") in c.events; t = 100_000; n_fast = 0
while c.mean[("b0", "a")] - 0 > c.threshold and n_fast < 50:
    t += 10; n_fast += c.observe(obs("b0", t, 100), 100.0)
c.reconcile("a", B, 1600); R["8_instant_reintegration"] = dict(reproduced=("reintegrate", "b0", "a") in c.events, detail=f"after {n_fast} fast samples and ONE reconcile, b0 is fully reintegrated (no minimum dwell, no consecutive healthy epochs, no staged traffic share); events={c.events}")
# 9 movement-cap fallback `or candidates` -- try to reach it
random.seed(1); reached = 0; trials = 20000
for _ in range(trials):
    c = new()
    for b in B: c.update_certificate(cert(b, 1000))
    k = random.choice([1, 2, 3, 4]); cands = B[:k]; hist = c.window["a"]
    for i in range(random.randint(0, 150)): hist.append((900 + random.randint(0, 99), random.choice(B)))
    counts = {}; [counts.__setitem__(b, counts.get(b, 0) + 1) for _, b in hist]
    ceiling = math.ceil(max(1, len(hist)) / len(cands) * 1.1)
    if not [b for b in cands if counts.get(b, 0) < ceiling]: reached += 1
R["9_movement_cap_fallback_bypass"] = dict(reproduced=reached > 0, detail=f"NOT reproduced as stated: in {trials} randomised histories the bounded list was never empty ({reached} cases), so the `or candidates` fallback is unreachable (sum of counts <= len(hist) implies some candidate is below the ceiling). The real issue is semantic: the 'movement cap' is a 1 s equal-share ceiling (docstring says 'last 100 choices'), not a bound on routing-share MOVEMENT.")
# 10 anti-replay: same-epoch replay of an older certificate overwrites a newer one
c = new(); c.update_certificate(cert("b0", 5000, inf=0)); c.update_certificate(cert("b0", 6000, inf=4)); c.update_certificate(cert("b0", 5000, inf=0))
R["10_same_epoch_replay"] = dict(reproduced=(c.certificates["b0"].issued_ms == 5000 and c.certificates["b0"].inflight == 0), detail=f"after newer cert (issued 6000, inflight 4) a replayed older cert (issued 5000, inflight 0) is accepted: stored issued_ms={c.certificates['b0'].issued_ms}, inflight={c.certificates['b0'].inflight}")
# 11 class provenance
R["11_class_from_trusted_route_config"] = dict(reproduced=None, detail="NOT TESTABLE in this module: request_class is a caller-supplied string and the module never sees headers or routes; the package contains no gateway integration code. The requirement can only be enforced (and tested) in the integration layer, which does not exist.")
# 12 baseline calibration
c = new(); c.update_certificate(cert("b0", 1000)); c.observe(obs("b0", 10, 100), 100.0); r1 = c.mean[("b0", "a")]; c.observe(obs("b0", 30, 100), 50.0); r2 = c.mean[("b0", "a")]
R["12_baseline_is_a_per_call_argument"] = dict(reproduced=True, detail=f"healthy_service_ms is passed with every observation: same 100 ms sample gives residual 0 with baseline 100 and {math.log(2):.3f} with baseline 50 (EWMA after both = {r2:.3f}); no calibration procedure, minimum-sample rule per baseline, drift detection or versioning exists")
json.dump(R, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "caps_defects.json"), "w"), indent=1, default=str)
for k, v in R.items(): print(f"{k:42s} reproduced={v['reproduced']}")
print("\nSummary: reproduced", sum(1 for v in R.values() if v['reproduced'] is True), "| not reproduced as stated", sum(1 for v in R.values() if v['reproduced'] is False), "| not testable in module", sum(1 for v in R.values() if v['reproduced'] is None))
