<!-- Dated amendment to the final decision package (GrayBench_Final_Package, 29 Nov 2026). Append the relevant section to the
end of each named file, or keep this file next to the package. The package files themselves were not edited. -->

# Amendment 2026-11-29-R1 to the final decision package (append-only)

**00_GRAYBENCH_FINAL_DECISION.md.**
- The verdict **SELECT WITH CONDITIONS** stands.
- **C5** is measurable through AT-K01; thresholds are fixed in a stamped M8 safety protocol before the first enforce run.
- A noise-calibration gate (R-009) is added before enforce mode.
- The system under test is implemented as **C3-CG2.1** (R-004). It is identical on every PREREG5 scenario; no reported result changes.

**04_FINAL_ALGORITHM_DESIGN.md.** Three additions:
- share-snapshot re-base on an epoch change (C3-CG2.1);
- guards on the current allow-listed R with cap release (R-005);
- censoring only for upstream-attributable outcomes (R-006).

Candidates kept out of the design until PREREG6: probes under util_high; γ-based attribution with a pod-level rule and a
calibrated variance floor.

**06_FINAL_SYSTEM_ARCHITECTURE.md.**
- §2 note "route strips x-graybench-* and x-gateway-destination-endpoint" is superseded by early removal with `ClientTrafficPolicy spec.headers.earlyRequestHeaders.remove` (R-002).
- "picker error or > 5 ms" becomes "picker error, picker budget exceeded, or Envoy `messageTimeout` reached", with explicit `failOpen: true` (R-003).
- §4 receipt binding: stream-bound in-band; picker nonce out-of-band; fallback receipts dropped unless Envoy reports the served host (R-008).
- §5 exchange message schema: as in R-012 and the architecture amendment A9.

**07_EXPERIMENTAL_PROTOCOL.md.**
- Real-study seeds `n = max(10, n_power)`, capped at 30 (R-016).
- Competitor arms per R-015.
- The B0 A/A adds slow-noise measurement and frozen-rule replay (AT-R03/R04).

**08_BENCHMARK_AND_RESULTS.md.** Unchanged. Exploratory audit results (EST-2, EST-2b, AUD-1) are reported in
`GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md` §3 and are not merged into the PREREG5 tables.

**09_FAILURE_AND_RISK_ANALYSIS.md.** Extended by `GRAYBENCH_UPDATED_RISK_REGISTER.md` (RR-01…RR-30) and threat table T1–T19.

**10_SCALABILITY_AND_DEPLOYMENT_DESIGN.md.** Adds:
- latency percentiles of the decision arithmetic (`evidence/gobench/latency.txt`);
- the observation that d-choice routing still filters all R candidates;
- proposed targets: p99.9 ≤ 5 ms, CPU ≤ 0.5 core per 1 000 req/s, ≤ 128 MB.

**13_SERVICE_AND_PRODUCT_SCOPE.md.**
- Offering 1 needs no application change and no picker; it depends on Gate B0 and the runner, not on Gate C0 (R-017).
- Offering 3 additionally requires the noise gate, the HA gate and an override_host security review.

**15_TWO_YEAR_IPD_ROADMAP.md.**
- Conditional PREREG6 between B0 and M8.
- New tests at C0 and M8 (acceptance matrix).
- G-B2 decision at month 17, analysis complete at month 18 (R-019).

**16_DECISION_LOG_AND_EXPERIMENT_DEVIATIONS.md.** Continued by `GRAYBENCH_REFINEMENT_DECISION_LOG.md` (R-001…R-022,
deviations 1–4 of the audit sets).
