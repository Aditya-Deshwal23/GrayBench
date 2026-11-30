# PREREG_AUDIT6 addendum 1 — EST-2b (exploratory), 29 Nov 2026

Written after EST-2 showed that autocorrelated noise breaks the bound's calibration (C3 pod-wide σ 0.30: 26.6 false
accusations per healthy cell-hour; C2c cell-level σ 0.30: 4.6), and **before** any EST-2b run. Stamped in
`AUDIT6_ADD1_STAMP.json`. Exploratory: candidate rules are compared on new seeds (77000+); nothing is adopted.

Reason (derivation in the refinement report §A-2): the posterior variance V = τ²v/(τ²+v), v = s²/W, assumes independent
residuals. Noise with correlation time θ adds roughly σ_slow²·θ/(θ+τ) to the variance of a cell's decayed mean, which V
ignores. Pod-wide slow noise enters μ through the pod effect α_b, so the peer test on μ accuses every class of that pod.

Rules (same receipts per run): `frozen` (μ − peer, z 1.645, 2 fresh ticks); `persist6` (frozen with 6 fresh ticks);
`gamma2t` (test the class-specific deviation γ = μ − β_k − α_b against its peer median, z 1.645, 2 fresh ticks);
`floor2t` (frozen with V + 0.02 variance floor); `gamma_floor2t` (both).
Healthy conditions: C0, C2c (cell OU σ 0.30, θ 2 s), C3 (pod OU σ 0.30, θ 5 s), C6 (heavy tail); R = 5 (20 runs) and
R = 10 (12 runs), 600 s. Detection: R = 5, single cell 2× and 3× at 0.5 / 1 / 2 / 5 receipts/s, and a whole-pod 2× fault at
2 receipts/s per cell, 25 runs each, 120 s, fault at 60 s.

Predictions: gamma2t removes most C3 accusations (pod-wide noise is absorbed by α_b) with single-cell detection close to
frozen, but does not accuse whole-pod faults (that protection would need a separate, slower pod-level rule); floor2t cuts
C2c accusations and costs 2×-fault detection at low rates; persist6 helps less than either and slows every detection.
