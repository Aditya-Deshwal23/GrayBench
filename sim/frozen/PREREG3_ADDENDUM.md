# Addendum to PREREG3.md (written AFTER validation, BEFORE any confirmatory seed was run)

Disclosure of design iteration on VALIDATION seeds (seeds 40000-40005; nothing below used confirmatory seeds 50000-50015):
1. Arms R, R_gate, R_cert, R_cert_gate, L, R_L, grip3 and the native/literature arms were pre-registered in PREREG3.md (SHA-256 prefix 3ef9416c124e182b).
2. After seeing validation results, two NEW arms were added: c3cls (C3-style ranking made class-conditioned) and c3caps (GRIP estimator + exclusion + probes with C3's cubic queue term).
   Their parameters were tuned on validation seeds only. The pre-registered hypotheses H-A..H-G and kill rules K-a..K-d are unchanged and apply as written to the CAPS arms.
3. Observation on validation seeds that motivates this addendum: no arm dominates; the p99 endpoint has a cliff (>= 1% failures saturate p99 at the timeout), so gated arms look very bad
   under overload by np99_aff but good by SLO goodput (good_aff). BOTH are reported; np99_aff stays the primary endpoint.

## Decision rule for the FINAL DESIGN (fixed now)
For each scenario s and arm a let m(a,s) = mean over the 16 confirmatory seeds of np99_aff; regret(a,s) = m(a,s) / min over ALL arms of m(.,s).
R1 (primary): the final design is the arm with the smallest MAX over the nine scenarios of regret (minimax regret); arms within 5% of the minimum are treated as tied and the SIMPLEST wins.
   Complexity order (simplest first): lor < peakpc < c3 < prequal < orca < orca_cls < c3cls < c3caps < R < R_cert < R_gate < L < R_L (gate/cert variants rank just above their base arm).
R2 (safety screen): an arm is eligible only if its regret is <= 2.0 in EVERY scenario.
R3 (sensitivity, reported not decisive): the same rule on SLO-goodput deficit (100 - good_aff + 1).
R4: if no CAPS-family or new arm has strictly lower max-regret than the best native arm (non-overlapping 95% bootstrap interval over seeds, 2,000 resamples), the recommendation is NATIVE-FIRST: build no new load-balancing controller;
    the project becomes a measurement and integration study around the best native/literature arm.
## Additional hypotheses for the new arms (confirmatory, 95% t-intervals on per-seed log ratios)
H-S1  c3cls vs c3: np99_aff reduction >= 15% with CI < 0 in each of cell2 and cell4u (class conditioning adds value over class-blind C3).
H-S2  c3caps vs c3cls: reduction >= 15% with CI < 0 in cell2 or cell4u (probes + exclusion + hierarchical estimator add value), otherwise they are dropped from the claim.
H-S3  non-inferiority of c3cls and of c3caps vs c3 in h2, h4u, fleet2, classw2, burst2u, capdrop2: CI upper bound < +5% in each.
H-S4  c3caps vs best native arm per scenario in cell2, cell4u, bypass2: reduction >= 10% with CI < 0 in at least 2 of 3; otherwise the new design is NOT justified for class faults over the native arm.
