// Package svc is the test backend used by cmd/svc (brief §S1, architecture §4): the four class handlers on distinct
// real resources (read: pod-local LRU cache, Postgres on a miss; list: Postgres through a per-pod pgx pool; search: a
// CPU scoring loop; export: the dependency stub through the pod's Toxiproxy sidecar), the admission semaphore in front
// of them, the testbed-only x-graybench-pod echo, /healthz and /readyz, and the dependency-stub role (P-M1.3).
//
// Still to come: the receipt v2 middleware and receipt log (P-M1.4; the current middleware stays in internal/feedback
// until then, decision D-023), faultd (P-M1.5), /probe and the ORCA emitter (later tasks).
package svc
