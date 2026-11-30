# GrayBench — refinement decision log

Append-only. Date of every entry: **2026-11-29**. These entries continue D-001…D-020 (final package `16_…`) and the
earlier entries in `progress-tracker.md` §8. Nothing earlier is rewritten. Where an entry supersedes earlier text, the
superseded passage is named and the dated amendment in `amendments/` carries the change.

Columns:
- **Cat.** A = safe now · B = new controlled experiment · C = real testbed · D = rejected.
- **Frozen?** whether a frozen decision, threshold or result changes.

| ID | Decision | Cat. | Evidence | Frozen? | Reversible? | Supersedes |
|---|---|---|---|---|---|---|
| R-001 | Document precedence for the refinement: 00 > later decision records (D-, R-) > architecture/project-overview > frozen specs and evidence > history. C3-CG v1 text in the six source files is historical where it conflicts with 00 | A | 00; directive | No | — | — |
| R-002 | Anti-spoofing control: client-supplied override header and all `x-graybench-*` headers are removed with `ClientTrafficPolicy spec.headers.earlyRequestHeaders.remove` (before routing). The HTTPRoute RequestHeaderModifier stays only as a second layer. On P1, use the metadata source if Envoy Gateway allows it | A + C | `SRC` EG docs: Endpoint Override reads a header; RequestHeaderModifier acts after routing; early modification acts before routing | No | yes | architecture §12 bullet 1, §7 Gate C0 header test; 06 §2 note |
| R-003 | Fail-open is configured explicitly: `failOpen: true`, explicit `messageTimeout` (start 10 ms, fixed from C0 data in FREEZE-R), explicit `processingMode`. Gate C0 adds a slow-picker test | A + C | `SRC` EG defaults: `failOpen` false, `messageTimeout` 200 ms, no headers sent without `processingMode` | No | yes | architecture §7 ("picker error or > 5 ms" implicit) |
| R-004 | **C3-CG2.1** = C3-CG2 + share-snapshot re-base on a pod epoch change (`cnt_snap ← acnt`, `own_snap ← own`). It is the implementation version of the approved system; golden vectors come from it. PREREG5 results remain the results of C3-CG2. C3-CG2.1 is identical wherever no pod counter resets, which includes every confirmatory scenario | A | `UNIT` XFAIL on frozen (snapshot 1 889 vs counter 1 376), candidate passes; `SIM` 36/36 stored confirmatory rows identical | No (implementation version; no result changes) | yes | ai-workflow-rules P03 "golden vectors from caps_policies.C3Caps" |
| R-005 | Capacity guards use the current allow-listed, Ready pod count `R_k(t)`; a cap-release rule moves EXCLUDED → STAGE (smallest lower bound first) when `excluded_k > ⌊R_k/2⌋` | A + C | `SRC`: fixed R in the reference | No (I3 unchanged; implemented as intended) | yes | architecture §6.5 (R implicit) |
| R-006 | Censoring only for upstream-attributable outcomes (UT, UR/UC, UF); never for downstream cancellation. If response flags are unavailable in ext_proc, censoring is disabled | A + C | `SRC`; `SIM`: removing the plausibility/epoch/censor bundle changed np99 only in the spoof scenario | No | yes | architecture §5.3 censoring sentence |
| R-007 | Clock rule clarified: timestamps from different clock domains are never subtracted. A pod-domain *duration* may be compared with a picker-domain duration only in `PlausibleService`, with tolerance `max(1 ms, 0.1 %·L)` | A | `SRC`: architecture §5.4 vs C3-CG2 plausibility bound | No (the fixation concerns timestamps) | yes | architecture §5.4 last sentence; code-standards §4.3 |
| R-008 | Receipt binding: in-band receipts are bound to their ext_proc stream; out-of-band receipts need a picker-generated nonce; `x-request-id` is never used for binding; fallback-served receipts are dropped unless Envoy reports the served host | A + C | `SRC`: EG request-ID default Generate; Envoy `selected_host_key` | No | yes | architecture §5.2 "(or the endpoint Envoy reports …)" |
| R-009 | **Noise-calibration gate** before any enforce-mode run: from B0 A/A receipts, slow-noise sd ≤ 0.10 (per class and per pod) and frozen-rule replay ≤ 0.02 false accusations per healthy cell-hour. If it fails, no enforce-mode run until a PREREG6 candidate passes; if none passes by G-P (month 12), the existing G-P rule applies | A (gate) + C | `SIM` EST-2: 26.6 (pod noise σ 0.30) and 4.6 (cell noise σ 0.30) per healthy cell-hour; 0 for σ ≤ 0.15 | No (adds a gate; no threshold relaxed) | yes | — |
| R-010 | The overload-recovery candidate (`cand_probe_hot`) is **not adopted**; it goes into PREREG6 | B | `SIM` AUD-1: restore 34.6 → 13.9 s, np99 unchanged | No | — | — |
| R-011 | Noise-robust attribution candidates (γ test + pod-level rule + calibrated floor) are **not adopted**; they go into PREREG6 if R-009 fails. Rejected outright: z = 2.326 globally, 6 fresh ticks, γ test alone | B / D | `SIM` EST-2b detection and false-rate tables | No | — | — |
| R-012 | C5 made measurable: two replicas, spread, PDB and the kill-one gate AT-K01. Thresholds are fixed in a stamped M8 safety protocol before the first enforce run | A + C | `SIM` stress picker-outage losses | No (C5 strengthened, not weakened) | — | 00 §1 C5 wording (kept; now testable) |
| R-013 | Gate C0 test list extended with AT-I03 (slow picker), AT-I05 (leak), AT-I06 (fallback binding), AT-I07 (config defaults), AT-I09 (header order), AT-I10 (flags). The spoof suite runs with the picker healthy, killed and slow | A | report §9 | No (adds tests) | — | architecture §7 Gate C0 list (kept, extended) |
| R-014 | Integration path selection criterion: Gate C0 selects the path that passes AT-I01…I11 with the lowest added latency; tie-break P2 (Service backendRefs kept, no InferencePool CRD). P3 stays research-only | A | `SRC` P1/P2 documentation facts | No (C0 still decides, as 00 says) | yes | architecture "P1 preferred" |
| R-015 | Real competitor arms: EG BackendUtilization with genuine per-class ORCA in two metric variants; per-class Peak-EWMA on the contrib build (all arms on P3 standalone Envoy if the contrib build cannot run on EG); LeastRequest; outlier detection. Equal tuning budget | A + C | `SRC` EG BackendUtilization fields; Envoy Peak-EWMA contrib requirements | No | — | M4.1 arm list (extended) |
| R-016 | Real confirmatory seeds: `n = max(10, n_power)`, capped at 30, with `n_power` from the A/A sd at δ = 20 %, power 0.8, Holm-adjusted α | A | `07` power table | No (resolves the 10 vs 20 conflict upward) | — | tracker M11.1 "≥ 10"; 07 "≥ 20" |
| R-017 | Stage 1 (Resilience Assessment) requires no application change and no picker; it depends on Gate B0 and the runner, not on Gate C0 | A | product analysis | No | yes | 13 §2 Offering 1 prerequisites |
| R-018 | Dated amendments issued for the six source-of-truth files (append-only) | A | `SRC` drift | No | — | — |
| R-019 | G-B2: decision at month 17 (tracker), analysis complete at month 18 (00, 15); C4 wording "month 18" means analysis complete | A | tracker §5 vs 00 §1 | No | — | — |
| R-020 | Rejected (D): shared picker as default; any coordination layer (Raft, etcd, Redis); ML noise models; adaptive switching; picker-side retries or hedging; Kafka/NATS; a second database; a service mesh; console routing controls; re-tuning PREREG5 parameters on confirmatory or audit data | D | report §12–13; FIXATIONS 3, 4, 8 | No | — | — |
| R-021 | The observability catalog (report §8) is the specification for M7.5 and M9; no metric outside it is shown in the console | A | ui-context rules | No | yes | — |
| R-022 | Allow-list staleness > 30 s → fail open; class-table hash annotations, with the picker entering shadow mode on mismatch | A | `SRC` | No | yes | — |

## Experiment-set records (immutable)

| Set | Pre-registration | Stamp (IST) | Seeds | Runs | Use |
|---|---|---|---|---|---|
| AUDIT6 tests | `PREREG_AUDIT6.md` | 13:18:10 | 69100–69199 | 10 tests | characterisation of the frozen reference |
| EST-2 | `PREREG_AUDIT6.md` | 13:18:10 | 75000–75417, 75900–76099 | 418 healthy + 200 detection (each × 2 rules) | exploratory calibration |
| AUD-1 | `PREREG_AUDIT6.md` | 13:18:10 | 76000–76011 | 360 | exploratory edge cases |
| EST-2b | `PREREG_AUDIT6_ADD1.md` (written after EST-2/AUD-1 results, before any EST-2b run) | 13:23:43 | 77000–77127, 77900–78124 | 128 healthy + 225 detection (each × 5 rules) | exploratory candidate comparison |

**Deviations:**
1. A smoke test of `est2.py` and `est2b.py` ran on throwaway seeds 1–3 before stamping, to check the code executes; its results are not part of any analysis.
2. Prediction E2-3 (pod-wide noise ≤ 2× the i.i.d. rate) and E2-6 for C6 (≤ 2× C0 + 0.01) were **wrong**: 26.6 and 0.029 per healthy cell-hour respectively. Both are reported as stated, not re-defined.
3. The `analyze_*.py` scripts were written after the stamps and implement the stamped metric definitions.
4. EST-2's detection seeds (75900–76099) overlap numerically with AUD-1's seeds (76000–76011). The two experiments use different generators (estimator-only receipts vs. the full simulator), and neither tuned anything for the other. Both remain disjoint from every PREREG5 and earlier set; future sets start at 80000.
