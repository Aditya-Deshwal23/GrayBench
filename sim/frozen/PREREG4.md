# Pre-registration 4: native-first route-class guard (written BEFORE any run on seeds 60000-60015)

Why this experiment exists: PREREG3 rules K-a, K-b, K-c and R4 fired on the confirmatory data (seeds 50000-50015): receipt-driven per-request steering, leases and
snapshot certificates are not justified over the best native/literature arms, and no new per-request routing algorithm is strictly better at minimax regret.
The remaining candidate consistent with those rules uses ONLY native actuators driven by an out-of-band operator. It was designed AFTER seeing PREREG3 confirmatory
results, so it is evaluated on FRESH seeds 60000-60015 that no earlier step has used. No parameter is tuned: every parameter below is fixed now.
Unit tests (tests/test_switch.py) ran beforehand on seeds 3, 5, 7, 9 to check invariants only; no performance number was inspected.

Arms (10): lor, c3, c3cls, c3caps, peakpc, prequal (frozen PREREG3 parameters) and four operator variants:
 sw_ex_fast  EndpointSlice actuator, per-request backend duration stream (visible after <= 1.5 s)     <- PRIMARY
 sw_ex_prom  EndpointSlice actuator, per-pod/per-route histograms scraped every 15 s, +5 s lag
 sw_pc_fast  switch route class to per-class Peak-EWMA (Envoy contrib), fast evidence
 sw_pc_prom  same, scrape evidence
Fixed operator parameters: estimator = PREREG3 GRIP-3 estimator (tg2 0.36, wmin 3, decay max(4 s, 2 x scrape)); act when the posterior lower bound of the peer-relative
log slowdown > log 1.5 for 3 ticks (0.5 s) and fewer than ceil(R/2) pods of that class are accused; config propagation delay 2 s; exclusion bounded to 1 pod per class,
refused at measured occupancy >= 0.7, expiry 20 s x 2^(n-1) (cap 160 s), backoff reset after 60 s clean; pc revert after >= 10 s dwell and 3 ticks with every pod's upper
bound < log 1.4. Scenarios: the 9 PREREG3 scenarios unchanged. Endpoint: np99_aff (as PREREG3). Intervals: 95% Student-t on per-seed log ratios (df 15).

## Criteria
SW-1 (stretch) sw_ex_fast has the lowest max-regret of all 10 arms and its 95% bootstrap interval (2,000 seed resamples) lies entirely below that of the best non-operator arm.
SW-2 sw_ex_fast vs lor: >= 30% lower np99_aff with CI < 0 in EACH of cell2, cell4u, bypass2.
SW-3 sw_ex_fast vs lor: CI upper bound < +5% in EACH of h2, h4u, fleet2, classw2, burst2u, capdrop2 (do no harm).
SW-4 mean actions <= 0.5/run in each of h2, h4u, fleet2, classw2, burst2u, capdrop2; wrong-class actions <= 0.25/run in cell2, cell4u, bypass2;
     false exclusions (pod not degraded >= 1.4x for that class at decision time) <= 0.25/run in every scenario.
SW-5 cell2 median time fault-onset -> action effective <= 15 s (fast) / <= 45 s (prom); median fault-end -> restore/revert effective <= 45 s (fast) / <= 120 s (prom).
SW-6 sw_ex_prom vs lor: >= 15% lower np99_aff with CI < 0 in cell2 AND cell4u.
Reported, not gating: sw_* vs peakpc (healthy-state cost), vs c3caps and prequal (strongest algorithms), the pc actuator on SW-2..SW-4.

## Decision rule (fixed now)
D1 SW-2, SW-3 and SW-4 pass for sw_ex_fast -> the final product core is the native-first route-class guard with the EndpointSlice actuator.
D2 D1 and SW-6 pass -> scrape-based evidence is an acceptable no-sidecar onboarding mode.
D3 D1 fails but sw_pc_fast passes SW-2..SW-4 -> product core uses per-class Peak-EWMA switching (contrib Envoy build = integration risk).
D4 neither passes -> kill the operator; final project = real-contention testbed + measurement study + static native recommendation.
SW-1 decides only whether minimax superiority over the strongest literature arms may be claimed.
