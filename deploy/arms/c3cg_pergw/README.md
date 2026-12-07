# Arm `c3cg_pergw` — picker on P2 (Envoy Gateway ext_proc + Endpoint Override)

**What it is.** The integration path P2 of architecture amendment A6 (brief §S6): for every class HTTPRoute of
`graybench routes render`, one **EnvoyExtensionPolicy** sends the request headers to the picker over ext_proc, and one
**BackendTrafficPolicy** makes Envoy route to the endpoint named in the header the picker sets, falling back to
LeastRequest when the header is absent or invalid. Since P-M5.1 the picker is the **stub** (a uniformly random Ready
endpoint, `internal/picker`); the C3-CG2.1 logic replaces it in M7 without changing this arm. "Per gateway" refers to the
picker's state scope (D-018); the stub keeps no state.

**No manifests live here.** The objects are rendered from `deploy/classes.yaml` by runner code
(`runner/graybench_runner/arms.py`; `graybench arms render c3cg_pergw`), so no per-class YAML is written by hand. The
golden output is `runner/tests/testdata/arms_c3cg_pergw_golden.yaml`.

```sh
graybench arms list
graybench arms render c3cg_pergw          # print the 8 objects (4 classes × 2)
graybench arms apply c3cg_pergw           # refuses if another managed arm exists; waits until all are Accepted
graybench arms rollback                   # deletes every arm object by label; verifies the baseline
```

(`graybench` = `.venv/bin/python -m graybench_runner`.)

## Where every setting comes from

| Setting | Value | Source |
|---|---|---|
| ext_proc backend | Service `graybench-system/picker`, port 9002 (gRPC) | Helm chart `templates/picker.yaml`; brief §S5 "its own Deployment in graybench-system" |
| Cross-namespace reference | ReferenceGrant `graybench-system/picker-from-graybench-policies` (chart) | EG v1.9 API reference `BackendObjectReference.namespace`; cluster check 2026-12-07 (EG doc check §4 row F5) |
| `failOpen` | `true` | R-003; report §9 P2-1; brief §S6 |
| `messageTimeout` | `10ms` | report §9 P2-2 "Start at 10 ms and fix it from the C0 latency data" (final value: Gate C0 data, frozen in FREEZE-R) |
| `processingMode` | `request: {}` only (request headers; no body, no response) | report §9 P2-3; receipts (response phase) are M5.2 |
| Endpoint Override source | header `x-gateway-destination-endpoint` | report §9 row 1 (header source only on EG); `internal/feedback/headers.go` |
| Fallback LB | `LeastRequest` | report §9 P2-5 "Fallback LB = per-route LeastRequest" |
| Labels | `app.kubernetes.io/managed-by=graybench`, `arm=c3cg_pergw`, `graybench.io/class=<class>` | P-M5.1 task prompt; rollback by label (brief §S5 "Uninstall removes only objects labelled …") |
| Annotation | `graybench.io/classes-hash` = class-table hash | R-022 (routes and picker must agree on the table) |
| Early header removal | the Gateway's ClientTrafficPolicy (`graybench routes render`), not part of this arm | architecture amendment A7; R-002 |

Field names were checked on the EG v1.9 API reference and the installed v1.9.4 CRDs before writing
(`deploy/EG_V1_9_4_DOC_CHECK.md` §4).

## What the cluster shows (P-M5.1, development host, D-042)

With the arm applied, each Envoy replica's config dump has, per class, one ext_proc HTTP filter (disabled at the
listener, enabled only by its own route's `typed_per_filter_config`) with `failure_mode_allow: true`,
`message_timeout: 0.010s`, `processing_mode` request headers SEND and everything else SKIP, and the class route's cluster
uses `envoy.load_balancing_policies.override_host` (header `x-gateway-destination-endpoint`) with a `least_request`
fallback. EG creates **one ext_proc cluster per policy**, so each Envoy replica opens one gRPC connection per class to
the picker. Results of the integration tests: `deploy/TESTBED.md` §11.
