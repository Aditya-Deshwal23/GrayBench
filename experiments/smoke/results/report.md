# Experiment report: smoke

Numbers below are copied from per-run files; no aggregate measurements are inferred.

## smoke-healthy-baseline-91200-647d4149-a1

- Status: `rejected_baseline`
- Scenario: `healthy`
- Arm: `baseline`
- Seed: `91200`
- Host: development host (D-042) — not a measured result

- Failure: baseline failed after 2 attempts: pod graybench/postgres-migrate-n2p4x is not Ready; rollback: svc pod discovery: pod graybench/postgres-migrate-n2p4x is not Ready; pod graybench/postgres-migrate-n2p4x is not Ready

Collection summary: unavailable.

## smoke-f_cpu-baseline-91200-bd69f216-a1

- Status: `rejected_baseline`
- Scenario: `f_cpu`
- Arm: `baseline`
- Seed: `91200`
- Host: development host (D-042) — not a measured result

- Failure: baseline failed after 2 attempts: pod graybench/postgres-migrate-n2p4x is not Ready; stop fault: svc pod list is unavailable; rollback: svc pod discovery: pod graybench/postgres-migrate-n2p4x is not Ready; pod graybench/postgres-migrate-n2p4x is not Ready

Collection summary: unavailable.

## smoke-healthy-baseline-91200-647d4149-a2

- Status: `rejected_baseline`
- Scenario: `healthy`
- Arm: `baseline`
- Seed: `91200`
- Host: development host (D-042) — not a measured result

- Failure: baseline failed after 2 attempts: HTTPRoute route-export conditions not True: Accepted, Programmed; rollback: HTTPRoute route-export conditions not True: Accepted, Programmed

Collection summary: unavailable.

## smoke-f_cpu-baseline-91200-bd69f216-a2

- Status: `rejected_baseline`
- Scenario: `f_cpu`
- Arm: `baseline`
- Seed: `91200`
- Host: development host (D-042) — not a measured result

- Failure: baseline failed after 2 attempts: HTTPRoute route-export conditions not True: Accepted, Programmed; rollback: HTTPRoute route-export conditions not True: Accepted, Programmed

Collection summary: unavailable.

## smoke-healthy-baseline-91200-647d4149-a3

- Status: `rejected_baseline`
- Scenario: `healthy`
- Arm: `baseline`
- Seed: `91200`
- Host: development host (D-042) — not a measured result

- Failure: baseline failed after 2 attempts: loadgen Job template contains an unfilled placeholder

Collection summary: unavailable.

## smoke-f_cpu-baseline-91200-bd69f216-a3

- Status: `rejected_baseline`
- Scenario: `f_cpu`
- Arm: `baseline`
- Seed: `91200`
- Host: development host (D-042) — not a measured result

- Failure: baseline failed after 2 attempts: loadgen Job template contains an unfilled placeholder

Collection summary: unavailable.

## smoke-healthy-baseline-91200-647d4149-a4

- Status: `ok`
- Scenario: `healthy`
- Arm: `baseline`
- Seed: `91200`
- Host: development host (D-042) — not a measured result

### Loadgen summary

- Complete: `True`
- Records: 5597
- Non-2xx: 0
- Client-overload drops: 0

| Class | Records | Non-2xx | Dropped | p50 latency (us) | p99 latency (us) |
|---|---:|---:|---:|---:|---:|
| export | 112 | 0 | 0 | 252496 | 561552 |
| list | 2115 | 0 | 0 | 30931 | 183088 |
| read | 2144 | 0 | 0 | 431 | 48297 |
| search | 1226 | 0 | 0 | 53347 | 231033 |

### Analysis script output

- Script: `experiments/smoke/analyze_smoke.py`
- Output: `results/analysis/smoke-healthy-baseline-91200-647d4149-a4.json`

```json
{
  "complete": true,
  "counts_by_class": {
    "export": {
      "dropped": 0,
      "non_2xx": 0,
      "p50_latency_us_2xx": 252496,
      "p99_latency_us_2xx": 561552,
      "records": 112
    },
    "list": {
      "dropped": 0,
      "non_2xx": 0,
      "p50_latency_us_2xx": 30931,
      "p99_latency_us_2xx": 183088,
      "records": 2115
    },
    "read": {
      "dropped": 0,
      "non_2xx": 0,
      "p50_latency_us_2xx": 431,
      "p99_latency_us_2xx": 48297,
      "records": 2144
    },
    "search": {
      "dropped": 0,
      "non_2xx": 0,
      "p50_latency_us_2xx": 53347,
      "p99_latency_us_2xx": 231033,
      "records": 1226
    }
  },
  "dropped_client_overload": 0,
  "non_2xx": 0,
  "records": 5597,
  "run_id": "smoke-healthy-baseline-91200-647d4149-a4"
}
```

## smoke-f_cpu-baseline-91200-bd69f216-a4

- Status: `rejected_baseline`
- Scenario: `f_cpu`
- Arm: `baseline`
- Seed: `91200`
- Host: development host (D-042) — not a measured result

- Failure: baseline failed after 2 attempts: could not create loadgen Job loadgen-idle-smoke-f_cpu-baseline-91200-bd69f216-a4-4bbdc272: ./.tools/bin/kubectl --context kind-graybench -n graybench create configmap loadgen-idle-smoke-f_cpu-baseline-91200-bd69f216-a4-4bbdc272 --from-file=spec.json=<local-path> --from-file=classes.yaml=./deploy/classes.yaml: exit 1: error: failed to create configmap: ConfigMap "loadgen-idle-smoke-f_cpu-baseline-91200-bd69f216-a4-4bbdc272" is invalid: metadata.name: Invalid value: "loadgen-idle-smoke-f_cpu-baseline-91200-bd69f216-a4-4bbdc272": a lowercase RFC 1123 subdomain must consist of lower case alphanumeric characters, '-' or '.', and must start and end with an alphanumeric character (e.g. 'example.com', regex used for validation is '[a-z0-9]([-a-z0-9]*[a-z0-9])?(\.[a-z0-9]([-a-z0-9]*[a-z0-9])?)*')

Collection summary: unavailable.

## smoke-f_cpu-baseline-91200-bd69f216-a5

- Status: `ok`
- Scenario: `f_cpu`
- Arm: `baseline`
- Seed: `91200`
- Host: development host (D-042) — not a measured result

### Loadgen summary

- Complete: `True`
- Records: 5649
- Non-2xx: 0
- Client-overload drops: 0

| Class | Records | Non-2xx | Dropped | p50 latency (us) | p99 latency (us) |
|---|---:|---:|---:|---:|---:|
| export | 121 | 0 | 0 | 253653 | 510020 |
| list | 2166 | 0 | 0 | 30653 | 93362 |
| read | 2077 | 0 | 0 | 367 | 47972 |
| search | 1285 | 0 | 0 | 52698 | 194663 |

### Analysis script output

- Script: `experiments/smoke/analyze_smoke.py`
- Output: `results/analysis/smoke-f_cpu-baseline-91200-bd69f216-a5.json`

```json
{
  "complete": true,
  "counts_by_class": {
    "export": {
      "dropped": 0,
      "non_2xx": 0,
      "p50_latency_us_2xx": 253653,
      "p99_latency_us_2xx": 510020,
      "records": 121
    },
    "list": {
      "dropped": 0,
      "non_2xx": 0,
      "p50_latency_us_2xx": 30653,
      "p99_latency_us_2xx": 93362,
      "records": 2166
    },
    "read": {
      "dropped": 0,
      "non_2xx": 0,
      "p50_latency_us_2xx": 367,
      "p99_latency_us_2xx": 47972,
      "records": 2077
    },
    "search": {
      "dropped": 0,
      "non_2xx": 0,
      "p50_latency_us_2xx": 52698,
      "p99_latency_us_2xx": 194663,
      "records": 1285
    }
  },
  "dropped_client_overload": 0,
  "non_2xx": 0,
  "records": 5649,
  "run_id": "smoke-f_cpu-baseline-91200-bd69f216-a5"
}
```
