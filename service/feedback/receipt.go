package feedback

// Receipt holds the receipt v2 fields named in the documents present in the workspace. Field
// names follow the documents exactly; the `receipt` tag records the documented name.
//
//   - pod, epoch, wait_us, svc_us: GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md §3 (A-3, A-9);
//   - inf, acnt (the v2 additions): AMENDMENT_architecture.md A1;
//   - acnt = admissions since the pod epoch started, uint64 with modular deltas: report §3 A-3,
//     AMENDMENT_code-standards.md §4 rule 11.
//
// NOT SPECIFIED in the workspace (06_FINAL_SYSTEM_ARCHITECTURE.md §4 is missing), and therefore
// not implemented: the header encoding, field order, version marker, the epoch format, the
// definition of the admission wait, and the meaning and unit of inf. WaitUs and Inf are
// pointers so that "not measured" is distinguishable from zero; the middleware leaves them nil.
type Receipt struct {
	Pod    string  `receipt:"pod"`
	Epoch  string  `receipt:"epoch"`
	WaitUs *uint64 `receipt:"wait_us"`
	SvcUs  uint64  `receipt:"svc_us"`
	Inf    *uint64 `receipt:"inf"`
	Acnt   uint64  `receipt:"acnt"`
}

// HeaderName is the documented feedback header name (GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md,
// AT-I05). The middleware does not attach the header yet, because the encoding is unspecified.
const HeaderName = "x-graybench-feedback"

// AcntDelta returns the number of admissions between two acnt readings of the same epoch,
// using modular uint64 arithmetic so that a counter wrap is handled (code-standards rule 11).
// Callers must not use it across an epoch change: acnt restarts at the start of each epoch.
func AcntDelta(prev, cur uint64) uint64 {
	return cur - prev
}
