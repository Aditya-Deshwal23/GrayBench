// Package svc will hold the test backend used by cmd/svc: handlers, the admission semaphore, the feedback
// middleware, the receipt log, the ORCA emitter, /probe and the depstub role (brief §R1).
//
// The feedback middleware stays in internal/feedback for now (its test uses an unexported helper of that package);
// it moves here in P-M1.4 together with the W11 measurement-boundary fix (decision D-023).
//
// Placeholder: no code yet (task P-M1.3).
package svc
