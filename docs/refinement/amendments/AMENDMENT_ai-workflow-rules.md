<!-- Append this block, unchanged, to the END of ai-workflow-rules.md. -->

---

## Amendment 2026-11-29-R1 (refinement audit; append-only)

**Applies to every prompt below that says "C3-CG".** Read it as **C3-CG2.1** (`00_GRAYBENCH_FINAL_DECISION.md`;
R-004). The reference implementation is `sim/gb5/c3cg2.py` with the options `COMMON_V2 + load="share"` of
`sim/gb5/prereg5_config.py`, plus the re-base fix in `sim/audit6/c3cg2_1_candidate.py:C3CG2_1`. Do not implement the v1
mechanisms named in the old text: `G_eff·inf`, VOI probes, 3-tick I6.

**P02 (M0.2):** also copy `gb5/` and `audit6/` unchanged and record their SHA-256 values (PREREG5_STAMP, FREEZE5,
AUDIT6_STAMP).

**P03 (M0.3):** generate golden vectors from `C3CG2_1`, including ≥ 3 vectors with a pod epoch change. Check parity
against all 540 stored `c3cg2_pg` confirmatory rows.

**P05 (M1.1):** besides pinning versions, re-verify every row of the refinement report §9 against the pinned Envoy
Gateway version's own documentation, and record each result.

**P12 (M2.3):** add receipt logging in A/A runs and the replay command `python -m runner.replay` (AT-R03/R04).

**P16–P17 (M5):** configure `failOpen: true`, an explicit `messageTimeout` and `processingMode`, and the early header removal
(`ClientTrafficPolicy spec.headers.earlyRequestHeaders.remove`). Implement tests AT-I01…AT-I11; the spoof test runs with the
picker healthy, killed and delayed.

**P20 (M6.3):** guards use the current allow-listed pod count; add the cap-release rule and property test AT-U03.

**P21 (M6.4):** censor only on upstream-attributable response flags (UT, UR/UC, UF); never on downstream cancellation.

**P24 (M7.2–M7.3):** evidence-exchange message schema and tests AT-U11, AT-U16.

**P26–P27 (M8):** tests AT-K01…AT-K06, AT-R05. Do not run enforce mode until AT-R03/R04 have passed.

**Never:** tune any PREREG5 or audit parameter, adopt a PREREG6 candidate without a recorded decision, or weaken a test to make it pass.
