// Package faultd will hold the fault implementations and the authenticated admin API. It runs inside svc on a
// separate admin port; there is no faultd binary (decision D-023, brief §A3 W10). Testbed only: product images
// never contain faultd (refinement report §5, T11).
//
// Purity: not pure (it changes resources on purpose); every network call has an explicit deadline.
//
// Placeholder: no code yet (task P-M1.5).
package faultd
