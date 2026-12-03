<!-- Append this block, unchanged, to the END of architecture.md. Do not edit the text above it. -->

---

## Amendment 2026-11-29-R1 (refinement audit; append-only)

**Status:** binding from 29 Nov 2026. It records decisions D-012…D-020 (final package `16_…`) and R-001…R-022
(`GRAYBENCH_REFINEMENT_DECISION_LOG.md`). The text above is kept as history. Where it conflicts with this block, this
block applies, in the precedence order of `00_GRAYBENCH_FINAL_DECISION.md`.

**A1. System under test (supersedes §6 heading and §6.1–§6.6 where they differ).** The system under test is **C3-CG2**,
implemented as **C3-CG2.1** (R-004). It differs from §6 as specified in the final package `04_FINAL_ALGORITHM_DESIGN.md` and
`06_FINAL_SYSTEM_ARCHITECTURE.md`:
- receipts are pooled across gateways in one evidence table;
- share-aware load replaces `G_eff`;
- the picker uses pod-reported occupancy;
- probes are sent only for EXCLUDED/STAGE cells, within one 1.5 % fleet budget;
- the queue exponent is 1;
- I6 requires **2** consecutive fresh ticks;
- receipt plausibility bound, pod-epoch reset, censoring;
- receipt v2 (`inf`, `acnt`).

C3-CG2.1 adds one change: on a pod epoch change, the share-estimator snapshots for that pod are re-based
(`cnt_snap ← acnt`, `own_snap ← own`).

**A2. Censoring (supersedes the censoring sentence of §5.3).** Censor (residual +2.5) only upstream-attributable outcomes:
route timeout (UT), upstream reset (UR/UC), upstream connection failure (UF). Never censor downstream resets or client
cancellations. If the picker cannot obtain Envoy response flags, censoring is off.

**A3. Clock model (clarifies §5.4).** Timestamps from different clock domains are never subtracted. Durations measured on
monotonic clocks in different domains may be compared in exactly one place, the plausibility bound
`S_eff = max(S_rep, L − w_rep)`. It is computed by a typed function with tolerance `max(1 ms, 0.1 %·L)`.

**A4. Receipt binding (supersedes "(or the endpoint Envoy reports, if the request fell back)" in §5.2).**
- In-band receipts are bound to their ext_proc stream.
- A receipt is accepted only if its `pod` equals the picker's own choice, or Envoy itself reports the served host (`selected_host_key` or an equivalent attribute; NOT VERIFIED).
- Out-of-band receipts must echo a picker-generated nonce. `x-request-id` is never used for binding.

**A5. Capacity guard under churn (adds to §6.4 and §13).** Guards use `R_k(t)`, the current number of allow-listed, Ready pods for
the class route. After every allow-list event and tick, while `excluded_k > ⌊R_k/2⌋`, move EXCLUDED → STAGE, smallest lower
bound first, and log `cap_release`. Removed pods drop their cells; new pods start FULL.

**A6. Integration (supersedes §7 P2 and the P1 preference).**
- P2 = EnvoyExtensionPolicy ext_proc + BackendTrafficPolicy **Endpoint Override** (header source; LeastRequest fallback); EnvoyPatchPolicy is no longer planned.
- Required settings: `failOpen: true`; explicit `messageTimeout` (start 10 ms); explicit `processingMode.request` (and `response` only for in-band receipts).
- Gate C0 selects the path that passes AT-I01…AT-I11 with the lowest added latency; tie-break P2.
- Gate C0 adds the tests AT-I03 (slow picker), AT-I05 (no feedback leak), AT-I06 (fallback binding), AT-I07 (config defaults), AT-I09 (header order), AT-I10 (flags). The spoof test runs with the picker healthy, killed and delayed.

**A7. Security (supersedes the control in §12, row 1).** Client-supplied override headers and all `x-graybench-*` headers are
removed with `ClientTrafficPolicy spec.headers.earlyRequestHeaders.remove`, which acts before routing. Envoy Gateway
applies the HTTPRoute RequestHeaderModifier only after routing, so it remains a second layer only. On P1, the override source
is dynamic metadata if Envoy Gateway allows it. Add threats T1–T19 from the refinement report §5 to this table.

**A8. Failure behaviour (corrects §13 row 1; adds rows).**
- Row 1: during a picker stall Envoy waits up to its configured `messageTimeout` (not the picker's 5 ms budget) and then proceeds without the header.
- Allow-list stale > 30 s → fail open.
- Class-table hash mismatch between routes and picker → picker enters shadow mode.
- Evidence exchange silent > 2 s → local evidence only.

**A9. Multi-gateway HA (adds to §8).**
- Two picker replicas, topology spread, PodDisruptionBudget `minAvailable: 1`.
- Evidence exchange messages carry `(replica_id, seq, pod_uid, epoch, class, ΔW, ΔM, n_fresh)`, applied at receive time; duplicates and older epochs are dropped.
- C5 is tested by AT-K01, with thresholds fixed in a stamped M8 safety protocol.
- The shared global picker stays a research arm only (D-018).

**A10. Noise calibration (new gate).** Before any enforce-mode run, the B0 A/A receipts must show slow-noise sd ≤ 0.10 and a
frozen-rule replay ≤ 0.02 false accusations per healthy cell-hour (R-009).

**A11. Known weaknesses (extends §6.9, all `SIM`).**
- Picker outages (+180–232 % vs in-proxy Peak-EWMA).
- Evidence-exchange outage or delay.
- Short or moving faults; a single gateway.
- Slow autocorrelated noise: 26.6 / 4.6 false accusations per healthy cell-hour at σ 0.30.
- Recovery stall while util_high.
