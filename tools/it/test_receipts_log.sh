#!/usr/bin/env bash
# IT receipts_log (P-M1.4): join svc receipt JSONL with loadgen requests by x-loadgen-id, then restore feedback=off.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
KUBECTL="$ROOT/.tools/bin/kubectl"
HELM="$ROOT/.tools/bin/helm"
CTX=kind-graybench
NS=graybench
EG_NS=envoy-gateway-system
DATA_DIR="$ROOT/.graybench-data"
LOADGEN_REF="$ROOT/bin/image/loadgen.ref"
SVC_REF="$ROOT/bin/image/svc.ref"
PICKER_REF="$ROOT/bin/image/picker.ref" # the chart deploys the picker since P-M5.1
CHART="$ROOT/deploy/helm/graybench"
TEMPLATE="$ROOT/deploy/testbed/templates/loadgen-job.yaml"
REPORT="$ROOT/tools/it/receipts_log_report.py"
ENVOY_SELECTOR=gateway.envoyproxy.io/owning-gateway-name=graybench,gateway.envoyproxy.io/owning-gateway-namespace=graybench
SEED=91120
RATE_PER_S=80
DURATION_S=60
NAME=receipts_log
RUN_ID="it-receipts-$(date -u +%Y%m%dt%H%M%Sz)"
REL_OUT="it/$NAME/$RUN_ID"
JOB="loadgen-$RUN_ID"
HOST_OUT="$DATA_DIR/$REL_OUT"
STATUS_DIR="$HOST_OUT/receipt-status"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/graybench-it.XXXXXX")"
declare -a PF_PIDS=()
RESTORED=0
IMAGES_LOADED=0

k() { "$KUBECTL" --context "$CTX" --request-timeout=10s "$@"; }
helm_feedback() {
  "$HELM" upgrade --install graybench "$CHART" --kube-context "$CTX" -n "$NS" \
    -f "$CHART/values-testbed.yaml" --set-file classesYaml="$ROOT/deploy/classes.yaml" \
    --set images.svc="$SVC_IMAGE" --set imageIDs.svc="$SVC_IMAGE_ID" \
    --set images.picker="$PICKER_IMAGE" --set imageIDs.picker="$PICKER_IMAGE_ID" \
    --set-string "svc.feedback=$1" --set-string "svc.runId=$2" --wait --timeout 6m
}
restore_off() {
  helm_feedback off none >/dev/null
  k -n "$NS" rollout status deployment/svc --timeout=300s
  RESTORED=1
  echo "receipt IT: svc.feedback=off restored"
}
cleanup() {
  for pid in "${PF_PIDS[@]}"; do
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  done
  k -n "$NS" delete job "$JOB" --ignore-not-found --cascade=foreground --wait=true --timeout=120s >/dev/null 2>&1 || true
  k -n "$NS" delete configmap "$JOB" --ignore-not-found >/dev/null 2>&1 || true
  if [[ "$RESTORED" == 0 && "$IMAGES_LOADED" == 1 ]]; then
    if ! helm_feedback off none >/dev/null || ! k -n "$NS" rollout status deployment/svc --timeout=300s; then
      echo "IT $NAME: FAIL cleanup could not restore svc.feedback=off" >&2
    fi
  fi
  rm -rf "$TMP"
}
trap cleanup EXIT

[[ -x "$KUBECTL" && -x "$HELM" ]] || { echo "IT $NAME: FAIL kubectl or helm missing (make tools)"; exit 1; }
[[ -d "$DATA_DIR" ]] || { echo "IT $NAME: FAIL no run-data folder (make kind-up)"; exit 1; }
[[ -f "$LOADGEN_REF" && -f "$SVC_REF" ]] || { echo "IT $NAME: FAIL image refs missing (make deploy-testbed)"; exit 1; }
k get --raw /readyz >/dev/null || { echo "IT $NAME: FAIL cluster '$CTX' not reachable (make kind-up)"; exit 1; }
read -r IMAGE _ <"$LOADGEN_REF"
read -r SVC_IMAGE SVC_IMAGE_ID <"$SVC_REF"
read -r PICKER_IMAGE PICKER_IMAGE_ID <"$PICKER_REF"
IMAGES_LOADED=1
TOKEN="$(k -n "$NS" get secret faultd-token -o jsonpath='{.data.token}' | python3 -I -c 'import sys,base64; print(base64.b64decode(sys.stdin.read()).decode("utf-8").strip())')"
[[ -n "$TOKEN" ]] || { echo "IT $NAME: FAIL faultd token unavailable"; exit 1; }

mkdir -p "$STATUS_DIR"
echo "run $RUN_ID: seed $SEED, $RATE_PER_S req/s for $DURATION_S s; receipts plain .jsonl"
helm_feedback log "$RUN_ID"
k -n "$NS" rollout status deployment/svc --timeout=300s

# Snapshot the five pod identities and open direct, bounded status connections outside Gateway routes.
k -n "$NS" get pods -l app.kubernetes.io/name=svc -o json >"$TMP/svc-pods.json"
python3 -I - "$TMP/svc-pods.json" "$TMP/svc-pods.tsv" <<'PY'
import json, sys
pods = json.load(open(sys.argv[1], encoding="utf-8"))["items"]
ready = [p for p in pods if any(c["type"] == "Ready" and c["status"] == "True"
                                for c in p.get("status", {}).get("conditions", []))]
if len(ready) != 5:
    sys.exit(f"expected 5 Ready svc pods, found {len(ready)}")
with open(sys.argv[2], "w", encoding="utf-8") as out:
    for p in sorted(ready, key=lambda x: x["metadata"]["name"]):
        out.write(f"{p['metadata']['uid']}\t{p['metadata']['name']}\n")
PY
while IFS=$'\t' read -r uid pod; do
  "$KUBECTL" --context "$CTX" --request-timeout=10s -n "$NS" port-forward --address 127.0.0.1 \
    "pod/$pod" ":9091" >"$TMP/port-forward-$uid.log" 2>&1 &
  PF_PIDS+=("$!")
  ready=0
  for _ in $(seq 1 30); do
    port="$(sed -n 's/^Forwarding from 127\.0\.0\.1:\([0-9][0-9]*\) -> 9091$/\1/p' \
      "$TMP/port-forward-$uid.log" | head -n 1)"
    if [[ -n "$port" ]] && curl --fail --silent --show-error --max-time 2 \
      -H "Authorization: Bearer $TOKEN" "http://127.0.0.1:$port/v1/receipt-log" >"$STATUS_DIR/status-$uid.json" &&
      python3 -I -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if "dropped" in d else 1)' \
        <"$STATUS_DIR/status-$uid.json"; then
      printf '%s\t%s\n' "$uid" "$port" >>"$TMP/status-ports.tsv"
      ready=1
      break
    fi
    sleep 1
  done
  [[ "$ready" == 1 ]] || { echo "IT $NAME: FAIL receipt status endpoint unavailable on $pod"; exit 1; }
done <"$TMP/svc-pods.tsv"

# Discover the two Ready Envoy targets; the loadgen continues to use only the gateway's allow-listed backends.
k -n "$EG_NS" get pods -l "$ENVOY_SELECTOR" -o json >"$TMP/envoy-pods.json"
k -n "$EG_NS" get services -l "$ENVOY_SELECTOR" -o json >"$TMP/envoy-services.json"
python3 -I - "$TMP/envoy-pods.json" "$TMP/envoy-services.json" "$TMP/targets.json" <<'PY'
import json, sys
pods, services = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:3])
ready = sorted((p for p in pods["items"] if not p["metadata"].get("deletionTimestamp")
                and any(c["type"] == "Ready" and c["status"] == "True"
                        for c in p.get("status", {}).get("conditions", []))),
               key=lambda p: p["metadata"]["name"])
ports = [pt for s in services["items"] for pt in s["spec"]["ports"] if pt["port"] == 80]
if len(ready) != 2 or len(ports) != 1 or not isinstance(ports[0].get("targetPort"), int):
    sys.exit(f"expected 2 Ready Envoy pods and one integer target port, found {len(ready)} and {ports}")
port = ports[0]["targetPort"]
json.dump([{"gateway_id": f"envoy-{i}", "addr": f"{p['status']['podIP']}:{port}", "share": 0.5}
           for i, p in enumerate(ready)], open(sys.argv[3], "w", encoding="utf-8"))
PY

python3 -I - "$TMP/targets.json" "$TMP/spec.json" "$RUN_ID" "$SEED" "$RATE_PER_S" "$DURATION_S" \
  "/graybench-data/$REL_OUT" <<'PY'
import json, sys
targets, out, run_id, seed, rate, duration, out_dir = sys.argv[1:8]
json.dump({
    "run_id": run_id, "scenario": "receipts-log-it", "seed": int(seed),
    "classes_path": "/etc/graybench/run/classes.yaml",
    "phases": [{"start_s": 0, "rate_per_s": float(rate)}],
    "duration_s": float(duration), "warmup_s": 0,
    "targets": json.load(open(targets, encoding="utf-8")),
    "host_header": "graybench.test", "max_inflight": 4096, "out_dir": out_dir,
}, open(out, "w", encoding="utf-8"), indent=2)
PY
k -n "$NS" create configmap "$JOB" --from-file=spec.json="$TMP/spec.json" \
  --from-file=classes.yaml="$ROOT/deploy/classes.yaml" >/dev/null
k -n "$NS" label configmap "$JOB" app.kubernetes.io/name=loadgen app.kubernetes.io/part-of=graybench \
  "graybench.io/run-id=$RUN_ID" >/dev/null
sed -e "s|__JOB_NAME__|$JOB|g" -e "s|__RUN_ID__|$RUN_ID|g" -e "s|__LOADGEN_CPU__|250m|g" -e "s|__IMAGE__|$IMAGE|g" \
  -e "s|__DEADLINE_S__|$((DURATION_S + 125))|g" "$TEMPLATE" >"$TMP/job.yaml"
grep -v '^ *#' "$TMP/job.yaml" | grep -q '__[A-Z_]*__' && { echo "IT $NAME: FAIL unfilled Job placeholder"; exit 1; }
k apply -f "$TMP/job.yaml" >/dev/null
job_state=""
for _ in $(seq 1 $((DURATION_S + 180))); do
  job_state="$(k -n "$NS" get job "$JOB" -o jsonpath='{range .status.conditions[?(@.status=="True")]}{.type}{" "}{end}' 2>/dev/null || true)"
  [[ "$job_state" == *Complete* || "$job_state" == *Failed* ]] && break
  sleep 1
done
pod="$(k -n "$NS" get pods -l "job-name=$JOB" -o jsonpath='{.items[0].metadata.name}')"
echo "--- loadgen log ($pod) ---"
k -n "$NS" logs "$pod" 2>&1 | cut -c1-400 | sed 's/^/  /'
echo "---"
[[ "$job_state" == *Complete* ]] || { echo "IT $NAME: FAIL loadgen job conditions '$job_state'"; exit 1; }
sleep 3

while IFS=$'\t' read -r uid port; do
  curl --fail --silent --show-error --max-time 2 \
    -H "Authorization: Bearer $TOKEN" "http://127.0.0.1:$port/v1/receipt-log" >"$STATUS_DIR/status-$uid.json"
done <"$TMP/status-ports.tsv"
for path in "$DATA_DIR/$RUN_ID"/receipts-*.jsonl; do
  [[ -f "$path" ]] || { echo "IT $NAME: FAIL no receipt logs under $DATA_DIR/$RUN_ID"; exit 1; }
  cp "$path" "$HOST_OUT/"
done

REPORT_OK=1
if report_out="$(python3 -I "$REPORT" "$HOST_OUT" "$STATUS_DIR" 2>&1)"; then
  printf '%s\n' "$report_out"
else
  printf '%s\n' "$report_out"
  REPORT_OK=0
fi

restore_ok=1
if restore_off; then
  echo "check feedback_off_restore: PASS svc deployment rolled out with feedback=off"
else
  echo "check feedback_off_restore: FAIL could not restore feedback=off"
  restore_ok=0
fi

if [[ "$REPORT_OK" == 1 && "$restore_ok" == 1 ]]; then
  echo "IT $NAME: PASS"
else
  echo "IT $NAME: FAIL"
  exit 1
fi
