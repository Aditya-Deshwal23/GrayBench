#!/usr/bin/env bash
# IT picker_echo (AT-I01, P-M5.1): dispatch accuracy of the picker stub on P2 — the share of requests served by the pod
# the picker chose. Fixed before any run (never changed after seeing results): loadgen seed 91601, 40 req/s (below the
# 80 req/s IT rate, to keep development-host stalls out of a dispatch test), a 260 s Poisson schedule (mean ≈ 10 400
# arrivals) of which the FIRST 10 000 by loadgen sequence number are evaluated; picker seed 91602; messageTimeout 10 ms
# (arm); criterion ≥ 99.9 %. Both Envoy replicas (share 0.5 each).
# Join (offline only; the picker never reads x-loadgen-id, W14): loadgen lid → HMAC = svc header-log x-loadgen-id →
# svc pod UID + HMAC(x-request-id) + HMAC(x-gateway-destination-endpoint) → picker decision by rid_hash; pod UID → IP
# from EndpointSlice snapshots; the loadgen x-graybench-pod echo must equal the svc log's pod UID.
# Mismatches are classified as Envoy fail-open (ext_proc stats before/after), picker budget overrun, invalid endpoint
# or true misroute. Development host: functional evidence only (PROXY + K8S-dev, D-042); no latency number is claimed.
set -euo pipefail
NAME=picker_echo
# shellcheck source=tools/it/picker_it_lib.sh
source "$(dirname "$0")/picker_it_lib.sh"
trap on_exit EXIT

LOADGEN_SEED=91601
PICKER_SEED=91602
RATE_PER_S=40
DURATION_S=260
FIRST_N=10000
TEMPLATE="$ROOT/deploy/testbed/templates/loadgen-job.yaml"
RUN_ID="it-picker-echo-$(date -u +%Y%m%dt%H%M%Sz)"
OUT="$DATA_DIR/it/$NAME/$RUN_ID"
JOB="loadgen-$RUN_ID"
preflight
mkdir -p "$OUT"
EXTRA_CLEANUP+=("k -n $NS delete job $JOB --ignore-not-found --cascade=foreground --wait=true --timeout=120s"
  "k -n $NS delete configmap $JOB --ignore-not-found")
echo "run $RUN_ID: loadgen seed $LOADGEN_SEED, $RATE_PER_S req/s for $DURATION_S s, first $FIRST_N evaluated; picker seed $PICKER_SEED"
make_key
HELM_CHANGED=1
helm_testbed --set picker.decisionLog=true --set-string picker.runId="$RUN_ID" --set picker.hmacSecret="$HMAC_SECRET" \
  --set picker.seed="$PICKER_SEED" \
  --set svc.debugHeaderLog=true --set svc.headerLogSecret="$HMAC_SECRET" --set-string svc.runId="$RUN_ID"
echo "picker: decision log on; svc: header log on (run $RUN_ID)"
apply_arm

k -n "$NS" get endpointslices -l kubernetes.io/service-name=svc -o json >"$OUT/endpointslices-before.json"
targets="[]"
while read -r pod ip; do
  envoy_admin "$pod" "/stats?filter=ext_proc" "$OUT/envoy-stats-before-$pod.txt"
  targets="$("$PY" -I -c 'import json,sys; t=json.loads(sys.argv[1]); t.append({"gateway_id": sys.argv[2], "addr": sys.argv[3] + ":10080", "share": 0.5}); print(json.dumps(t))' "$targets" "$pod" "$ip")"
done < <(envoy_pods)

"$PY" -I - "$TMP/spec.json" "$RUN_ID" "$LOADGEN_SEED" "$RATE_PER_S" "$DURATION_S" "/graybench-data/it/$NAME/$RUN_ID" "$targets" <<'PY'
import json, sys
out, run_id, seed, rate, duration, out_dir, targets = sys.argv[1:8]
json.dump({"run_id": run_id, "scenario": "picker-echo-it", "seed": int(seed),
           "classes_path": "/etc/graybench/run/classes.yaml",
           "phases": [{"start_s": 0, "rate_per_s": float(rate)}], "duration_s": float(duration), "warmup_s": 0,
           "targets": json.loads(targets), "host_header": "graybench.test", "max_inflight": 4096,
           "out_dir": out_dir}, open(out, "w", encoding="utf-8"), indent=2)
PY
k -n "$NS" create configmap "$JOB" --from-file=spec.json="$TMP/spec.json" \
  --from-file=classes.yaml="$ROOT/deploy/classes.yaml" >/dev/null
sed -e "s|__JOB_NAME__|$JOB|g" -e "s|__RUN_ID__|$RUN_ID|g" -e "s|__LOADGEN_CPU__|250m|g" -e "s|__IMAGE__|$LOADGEN_IMAGE|g" \
  -e "s|__DEADLINE_S__|$((DURATION_S + 125))|g" "$TEMPLATE" >"$TMP/job.yaml"
grep -v '^ *#' "$TMP/job.yaml" | grep -q '__[A-Z_]*__' && { echo "unfilled Job placeholder"; exit 1; }
k apply -f "$TMP/job.yaml" >/dev/null
echo "loadgen Job $JOB started ($(date -u +%T) UTC)"
job_state=""
for _ in $(seq 1 $((DURATION_S + 240))); do
  job_state="$(k -n "$NS" get job "$JOB" -o jsonpath='{range .status.conditions[?(@.status=="True")]}{.type}{" "}{end}' 2>/dev/null || true)"
  [[ "$job_state" == *Complete* || "$job_state" == *Failed* ]] && break
  sleep 1
done
echo "loadgen Job: ${job_state:-no condition} ($(date -u +%T) UTC)"
[[ "$job_state" == *Complete* ]] || { finish FAIL "loadgen job conditions '$job_state'"; exit 1; }

while read -r pod ip; do
  envoy_admin "$pod" "/stats?filter=ext_proc" "$OUT/envoy-stats-after-$pod.txt"
done < <(envoy_pods)
k -n "$NS" get endpointslices -l kubernetes.io/service-name=svc -o json >"$OUT/endpointslices-after.json"
k -n "$PICKER_NS" logs deploy/picker --tail=-1 >"$OUT/picker.log" 2>&1 || true

old_svc="$(pods_of "$NS" svc)"; old_picker="$(pods_of "$PICKER_NS" picker)"
graybench arms rollback >/dev/null && ARM_APPLIED=0
helm_testbed && HELM_CHANGED=0
# shellcheck disable=SC2086
wait_gone "$NS" $old_svc
# shellcheck disable=SC2086
wait_gone "$PICKER_NS" $old_picker
echo "arm rolled back, defaults restored, old pods terminated"
cp "$DATA_DIR/$RUN_ID"/picker-decisions-*.jsonl "$DATA_DIR/$RUN_ID"/svc-headers-*.jsonl "$OUT/"

"$PY" -I - "$OUT" <<'PY'
import pathlib, sys
out = pathlib.Path(sys.argv[1])
def read(p):
    return {l.split(":")[0].strip(): int(l.split(":")[1]) for l in p.read_text().splitlines() if ": " in l}
for before in sorted(out.glob("envoy-stats-before-*.txt")):
    pod = before.name[len("envoy-stats-before-"):-4]
    a, b = read(before), read(out / f"envoy-stats-after-{pod}.txt")
    keys = ("streams_started", "stream_msgs_sent", "stream_msgs_received", "streams_failed", "failure_mode_allowed",
            "message_timeouts", "rejected_header_mutations", "spurious_msgs_received")
    d = {k: b.get(f"http.http-10080.ext_proc.{k}", 0) - a.get(f"http.http-10080.ext_proc.{k}", 0) for k in keys}
    print(f"envoy ext_proc stats delta {pod}: " + " ".join(f"{k}={v}" for k, v in d.items()))
PY
grep '"msg":"stats"' "$OUT/picker.log" | tail -1 | cut -c1-600 || true

if "$PY" -I "$REPORT" echo "$OUT" "$KEY_FILE" "$FIRST_N" | tee "$OUT/report.txt"; then
  finish PASS "$(grep -E '^check (dispatch_accuracy|true_misroutes)' "$OUT/report.txt" | sed 's/^check //' | tr '\n' ';')"
else
  finish FAIL "$(grep -E '^check (dispatch_accuracy|true_misroutes|enough_requests|join_path_echo|foreign_header)' "$OUT/report.txt" | sed 's/^check //' | tr '\n' ';')"
fi
