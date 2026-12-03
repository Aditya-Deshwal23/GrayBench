<!-- Append this block, unchanged, to the END of ui-context.md. -->

---

## Amendment 2026-11-29-R1 (refinement audit; append-only)

The console stays strictly read-only with respect to routing decisions. It shows only metrics from the catalog in the
refinement report §8, each with its unit and age; values older than twice their update period are shown as **stale**.

**Additions:**
- **§5.5 Picker inspector:**
  - fail-open counts by reason;
  - evidence freshness per cell (`graybench_cell_last_receipt_age_seconds`);
  - guard blocks by guard;
  - cap releases;
  - share estimates per gateway with their age;
  - evidence-exchange age per peer;
  - class-table hash.
- **§5.6 Testbed:** a noise-calibration panel from A/A runs — slow-noise sd per class and per pod, and the replayed false-accusation rate with its 95 % interval — clearly labelled as measurement, not control.
- **§5.7 Audit:** `cap_release` events and mode changes alongside exclusions and recoveries.
- **§6 States:** "stale" is a first-class state for every metric widget.
- **§11 Strict rules:** no invented, interpolated or decorative metrics; simulation results are always labelled `SIM`.
