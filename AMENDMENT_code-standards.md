<!-- Append this block, unchanged, to the END of code-standards.md. -->

---

## Amendment 2026-11-29-R1 (refinement audit; append-only)

**§4 rule 3 (clarification).** The rule covers timestamps and stays as written. Add: a duration measured on a pod clock
(`PodDurUs`) and one measured on the picker clock (`PickerDurUs`) may be compared only inside
`feedback.PlausibleService(l PickerDurUs, w, s PodDurUs) PodDurUs`, with tolerance `max(1 ms, 0.1 %·l)`. A lint check
forbids every other arithmetic between the two types (AT-U09).

**§4 rule 5 (clarification).** The Envoy ext_proc `messageTimeout` must be set explicitly in the EnvoyExtensionPolicy (Envoy
Gateway's default is 200 ms), and so must `failOpen: true` and `processingMode`.

**§4 new rule 10 (capacity guard).** Every guard reads the current allow-listed, Ready pod count of the class; a cap-release
step keeps `excluded ≤ ⌊R_now/2⌋` after every allow-list event (property test AT-U03).

**§4 new rule 11 (counters).** Receipt counters (`acnt`) are uint64 with modular deltas; on a pod epoch change, every snapshot
derived from that pod's counters is re-based.

**§6 additions.** Export exactly the metric catalog in the refinement report §8, each with a unit and an age or per-tick
update. Decision traces hash request IDs and never contain query strings, auth or cookie headers, or client IPs.

**§7 correction.** "Strip internal headers at the route" becomes: strip client-supplied override and `x-graybench-*`
headers **before routing** with `ClientTrafficPolicy spec.headers.earlyRequestHeaders.remove`; keep the route filter as a
second layer.

**§8 additions.** Property tests AT-U03 (churn), AT-U11 (exchange idempotency); fuzz AT-U10 (10 min); golden vectors from
C3-CG2.1 including ≥ 3 epoch-change vectors (AT-U01).
