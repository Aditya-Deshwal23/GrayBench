// Package picker will hold the GrayBench picker: the ext_proc server behind Envoy Gateway, the allow-list
// watcher, modes, state scopes, the evidence exchange between replicas, the fail-safe wrapper, the state API,
// metrics and the audit log (brief §R1). I/O lives here, not in the pure core (internal/c3cg).
//
// Placeholder, empty on purpose. The picker (C3-CG2, implemented as C3-CG2.1, behind Envoy Gateway ext_proc)
// is not needed for Gate B0 (decision R-017) and is not started. Its Go core is planned for M6–M7 (action plan
// sequence, Step 4), and golden vectors must come from C3-CG2.1 (AMENDMENT_ai-workflow-rules.md P03).
//
// Do not add code here until the user asks for picker work.
package picker
