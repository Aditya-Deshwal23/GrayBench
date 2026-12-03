# Pre-registration: decision experiment for CAPS-LB (written BEFORE any validation or confirmatory run of this experiment)

Question: in a multi-gateway deployment with SHARED backend capacity, does (a) backend-attested per-class evidence ("receipts") and/or (b) backend-enforced
capacity (a simple admission gate, or disjoint concurrency leases) give a MATERIAL incremental benefit over the strongest NATIVE alternatives
(least-request, per-class Peak-EWMA, Envoy Gateway BackendUtilization/ORCA - global and per-class custom metric - Prequal-style, C3-style), with and without a
backend gate? All simulator results are SIMULATED evidence; ORCA, C3 and Prequal are APPROXIMATIONS (see ALGORITHM notes).

Seeds: validation/tuning 40000-40005; confirmatory 50000-50015 (16 paired seeds; workload, faults, telemetry fixed by (seed, scenario), identical across arms).
Scenarios (scen3.py): h2, h4u (healthy, 2 / 4 unequal gateways); cell2, cell4u (class-specific x8 fault, 2 / 4 unequal gateways); fleet2 (fleet-wide x2), classw2 (class-wide) = negative controls;
burst2u (arrival rate x2 for 25 s, 80/20 gateway shares: over-allocation test); bypass2 (30% of traffic bypasses CAPS through a native gateway, cell fault); capdrop2 (fleet-wide concurrency 4 -> 3 at 50 s).
Primary endpoint: np99_aff (p99 of latency/SLO of the affected classes in the fault/burst window; all classes over the measured period if no window); failures (timeouts AND backend rejections that exhaust the single retry) enter percentiles at the 3000 ms timeout.
Secondary: good_aff, np99_unaff, goodput, fail_pct, rejects, retries, overcap_frac (fraction of admissions that exceed the notional cap of 1.5 x slots), peak in-system, extra load.
Tuning (validation seeds only, objective = mean log np99_aff over cell2, cell4u, burst2u, h4u, fleet2, bypass2): backend cap ratio {1.25, 1.5, 2.0} (tuned on lor_gate, then shared by every gated/leased arm),
ORCA report period {1,3,10 s} (global and per-class separately), CAPS routing rule {argmin, p2c}, lease reserve fraction {0.10, 0.15, 0.25}. Best NATIVE arm per scenario chosen on validation seeds
among {lor, lor_gate, peakpc, peakpc_gate, orca, orca_gate, orca_cls, orca_cls_gate, prequal, c3, c3_gate}. Everything frozen (SHA-256 manifest) before the confirmatory run.

Arms: native: lor, lor_gate, peakpc, peakpc_gate, orca, orca_gate, orca_cls, orca_cls_gate, prequal, c3, c3_gate; historical: grip3 (gateway-local evidence, argmin);
CAPS family: R (receipt evidence), R_gate, R_cert (receipts + snapshot headroom certificates, the CAPS reference design), R_cert_gate, L (leases + least-request inside quota), R_L (receipts + leases).

## Hypotheses and thresholds (all intervals: 95% Student-t on per-seed log ratios, df = 15)
H-A  multi-gateway harm is real: grip3 vs lor in h4u: np99_aff >= +20% worse.
H-C1 CAPS evidence value: the BEST CAPS arm among {R, R_gate, R_cert, R_cert_gate, R_L}, chosen on validation, vs the best NATIVE arm of that scenario: np99_aff reduction >= 10% with CI < 0 in at least 2 of {cell2, cell4u, bypass2}.
H-C2 do-no-harm: same CAPS arm vs best native: CI upper bound < +5% in each of {h2, h4u, fleet2, classw2, capdrop2}.
H-D  leases justified only if R_L vs R_gate gives >= 5% lower np99_aff (CI < 0) in burst2u or bypass2, OR >= 30% fewer rejects at no worse np99_aff; otherwise the gate suffices and leases are dropped.
H-E  snapshot certificates are not reservations: R_cert has overcap_frac > 0 in burst2u; R_gate and R_L have overcap_frac == 0 in every scenario (invariant check).
H-F  receipts vs ORCA per-class metrics: R_gate vs orca_cls_gate: >= 5% lower np99_aff (CI < 0) in cell2 and cell4u; otherwise per-class receipts add nothing beyond ORCA named metrics.
H-G  overhead: rejects <= 2% of dispatches in h2/h4u/fleet2/classw2 for R_gate; extra_load <= 1.03 for all CAPS arms.
## Kill / simplification rules (decided now)
K-a  H-C1 fails -> backend-attested receipts + steering are NOT justified over native; the final project is native-first (ORCA/Peak-EWMA) + backend admission gate + measurement study.
K-b  H-D fails -> leases are dropped (simpler gate retained); escrow/Doorman-style leases documented as a rejected alternative with their invariant tests.
K-c  H-C2 fails -> unsafe; do not deploy the failing mechanism.
K-d  H-E invariant violation (overcap_frac > 0 for gate/lease arms) -> simulator or mechanism defect; stop and fix before interpreting.
