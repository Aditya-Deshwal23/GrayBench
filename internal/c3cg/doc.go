// Package c3cg will hold the algorithm core of C3-CG2.1 (the implementation version of C3-CG2, the system under
// test): cells, backbone, shrinkage, bounds, guards, states, cap release, share, probes and ψ (brief §R1).
//
// Purity: PURE. No I/O, no time.Now, no globals, an injected RNG, no logging (reasons are returned instead).
// Frozen constants and invariants: brief §C1 and §F4. Golden vectors come from C3-CG2.1 only.
//
// Placeholder: no code yet (tasks P-M6.1 to P-M6.4).
package c3cg
