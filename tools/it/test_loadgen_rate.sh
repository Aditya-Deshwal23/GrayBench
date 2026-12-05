#!/usr/bin/env bash
# IT loadgen_rate (P-M1.6; tracker M1.6, ai-workflow P09). Runs the loadgen Job in kind at 1 000 req/s for 60 s against
# the two Envoy pods of Gateway graybench/graybench (shares 0.5 / 0.5; pod IPs and the listener port are discovered
# here) and checks the run summary:
#   envoy_targets  exactly 2 Ready Envoy pods; target port = the Envoy Service's targetPort for port 80
#   job            the Job completes (exit 0); pod QoS Guaranteed; the pod runs the image `make images` loaded
#                  (bin/image/loadgen.ref tag: node repo digest + logged version)
#   rate           measured-window achieved rate within 2 % of 1 000 req/s
#   dropped        dropped client_overload = 0, every scheduled arrival sent, run complete
#   records        requests.jsonl.gz has one line per arrival with the §E9 keys (incl. `feedback_header`, Amendment
#                  2026-12-04-W5), in order; the key list is tools/it/loadgen_record_keys.json, shared with the
#                  receipts_log report and pinned to loadgen.RecordFields by a Go test (P-M1.7b)
# Also prints the achieved rate per gateway, the status and error counts and the send lag. Statuses do not matter yet
# (no backend: Envoy answers 404). Needs `make kind-up` and `make images` first. Prints "check <name>: PASS|FAIL …"
# and finally "IT loadgen_rate: PASS|FAIL …"; exit 0 only on PASS. Run data stays in
# .graybench-data/it/loadgen_rate/<run_id>/ (git-ignored); the Job and its ConfigMap are deleted at the end.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
KUBECTL="$ROOT/.tools/bin/kubectl"
CTX=kind-graybench
NS=graybench
EG_NS=envoy-gateway-system
DATA_DIR="$ROOT/.graybench-data"
REF_FILE="$ROOT/bin/image/loadgen.ref"
TEMPLATE="$ROOT/deploy/testbed/templates/loadgen-job.yaml"
RECORD_KEYS="$ROOT/tools/it/loadgen_record_keys.json"
ENVOY_SELECTOR=gateway.envoyproxy.io/owning-gateway-name=graybench,gateway.envoyproxy.io/owning-gateway-namespace=graybench
# Unit-test seed block 69000–69099 (experiments/SEED_REGISTRY.md); 69010 = this IT.
SEED=69010
RATE_PER_S=1000
DURATION_S=60
TOLERANCE=0.02

k() { "$KUBECTL" --context "$CTX" "$@"; }

[[ -x "$KUBECTL" ]] || { echo "IT loadgen_rate: FAIL kubectl missing (make tools)"; exit 1; }
[[ -d "$DATA_DIR" ]] || { echo "IT loadgen_rate: FAIL no run-data folder (make kind-up)"; exit 1; }
[[ -f "$REF_FILE" ]] || { echo "IT loadgen_rate: FAIL $REF_FILE missing (make images)"; exit 1; }
k get --raw /readyz >/dev/null 2>&1 || { echo "IT loadgen_rate: FAIL cluster '$CTX' not reachable (make kind-up)"; exit 1; }
read -r IMAGE IMAGE_ID <"$REF_FILE"

FAILED=()
TOTAL=0
report() { # report <name> <PASS|FAIL> <detail>
  TOTAL=$((TOTAL + 1))
  echo "check $1: $2 $3"
  [[ "$2" == PASS ]] || FAILED+=("$1")
}
finish() {
  if [[ ${#FAILED[@]} -eq 0 ]]; then
    echo "IT loadgen_rate: PASS $TOTAL/$TOTAL checks"
    exit 0
  fi
  echo "IT loadgen_rate: FAIL ${#FAILED[@]}/$TOTAL checks failed: ${FAILED[*]}"
  exit 1
}

RUN_ID="it-loadgen-rate-$(date -u +%Y%m%dt%H%M%Sz)"
JOB="loadgen-$RUN_ID"
REL_OUT="it/loadgen_rate/$RUN_ID"
HOST_OUT="$DATA_DIR/$REL_OUT"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/graybench-it.XXXXXX")"
cleanup() {
  k -n "$NS" delete job "$JOB" --ignore-not-found --cascade=foreground --wait=true --timeout=120s >/dev/null 2>&1 || true
  k -n "$NS" delete configmap "$JOB" --ignore-not-found >/dev/null 2>&1 || true
  rm -rf "$TMP"
}
trap cleanup EXIT

# --- envoy_targets ----------------------------------------------------------------------------------------------
k -n "$EG_NS" get pods -l "$ENVOY_SELECTOR" -o json >"$TMP/pods.json"
k -n "$EG_NS" get services -l "$ENVOY_SELECTOR" -o json >"$TMP/svc.json"
targets_out="$(python3 -I - "$TMP/pods.json" "$TMP/svc.json" "$TMP/targets.json" 2>&1 <<'PY'
import json, sys
pods, svcs = (json.load(open(a, encoding="utf-8")) for a in sys.argv[1:3])
def ready(p):
    return any(c["type"] == "Ready" and c["status"] == "True" for c in p.get("status", {}).get("conditions", []))
live = sorted((p for p in pods["items"] if not p["metadata"].get("deletionTimestamp") and ready(p)),
              key=lambda p: p["metadata"]["name"])
ports = [pt for s in svcs["items"] for pt in s["spec"]["ports"] if pt["port"] == 80]
if len(live) != 2 or len(ports) != 1 or not isinstance(ports[0].get("targetPort"), int):
    print(f"FAIL\t{len(live)} Ready Envoy pods, port-80 entries {ports}")
    sys.exit(0)
port = ports[0]["targetPort"]
targets = [{"gateway_id": f"envoy-{i}", "addr": f"{p['status']['podIP']}:{port}", "share": 0.5}
           for i, p in enumerate(live)]
json.dump(targets, open(sys.argv[3], "w", encoding="utf-8"))
print("PASS\t" + ", ".join(f"{t['gateway_id']}={p['metadata']['name']}@{t['addr']} ({p['spec']['nodeName']})"
                           for t, p in zip(targets, live)))
PY
)" || targets_out="FAIL	discovery script failed: ${targets_out//$'\n'/ }"
IFS=$'\t' read -r st detail <<<"$targets_out"
report envoy_targets "$st" "$detail"
[[ "$st" == PASS ]] || finish

# --- job ----------------------------------------------------------------------------------------------------------
python3 -I - "$TMP/targets.json" "$TMP/spec.json" "$RUN_ID" "$SEED" "$RATE_PER_S" "$DURATION_S" "/graybench-data/$REL_OUT" <<'PY'
import json, sys
targets_path, out, run_id, seed, rate, duration, out_dir = sys.argv[1:8]
spec = {
    "run_id": run_id, "scenario": "it-loadgen-rate", "seed": int(seed),
    "classes_path": "/etc/graybench/run/classes.yaml",
    "phases": [{"start_s": 0, "rate_per_s": float(rate)}], "duration_s": float(duration), "warmup_s": 0,
    "targets": json.load(open(targets_path, encoding="utf-8")),
    "host_header": "graybench.test", "max_inflight": 4096, "out_dir": out_dir,
}
json.dump(spec, open(out, "w", encoding="utf-8"), indent=2)
PY
k -n "$NS" create configmap "$JOB" --from-file=spec.json="$TMP/spec.json" \
  --from-file=classes.yaml="$ROOT/deploy/classes.yaml" >/dev/null
k -n "$NS" label configmap "$JOB" app.kubernetes.io/name=loadgen app.kubernetes.io/part-of=graybench \
  graybench.io/run-id="$RUN_ID" >/dev/null
# Longest request timeout: export 4 500 + 500 ms; plus 120 s for scheduling and start-up.
sed -e "s|__JOB_NAME__|$JOB|g" -e "s|__RUN_ID__|$RUN_ID|g" -e "s|__LOADGEN_CPU__|1|g" -e "s|__IMAGE__|$IMAGE|g" \
  -e "s|__DEADLINE_S__|$((DURATION_S + 5 + 120))|g" "$TEMPLATE" >"$TMP/job.yaml"
grep -v '^ *#' "$TMP/job.yaml" | grep -q '__[A-Z_]*__' && { echo "IT loadgen_rate: FAIL unfilled placeholder in the Job"; exit 1; }
echo "run $RUN_ID: image $IMAGE, seed $SEED, $RATE_PER_S req/s for $DURATION_S s, out $HOST_OUT"
start_s=$(date +%s)
k apply -f "$TMP/job.yaml" >/dev/null
job_state=""
for _ in $(seq 1 $((DURATION_S + 180))); do
  job_state="$(k -n "$NS" get job "$JOB" -o jsonpath='{range .status.conditions[?(@.status=="True")]}{.type}{" "}{end}' 2>/dev/null || true)"
  [[ "$job_state" == *Complete* || "$job_state" == *Failed* ]] && break
  sleep 1
done
end_s=$(date +%s)
pod="$(k -n "$NS" get pods -l job-name="$JOB" -o jsonpath='{.items[0].metadata.name}')"
echo "--- loadgen log ($pod) ---"
k -n "$NS" logs "$pod" 2>&1 | sed 's/^/  /'
echo "---"
qos="$(k -n "$NS" get pod "$pod" -o jsonpath='{.status.qosClass}')"
pod_image_id="$(k -n "$NS" get pod "$pod" -o jsonpath='{.status.containerStatuses[0].imageID}')"
node="$(k -n "$NS" get pod "$pod" -o jsonpath='{.spec.nodeName}')"
# Image identity: `kind load` re-imports the image under its own manifest digest, so the docker-side ID in the .ref file
# is not what the node reports. Instead: the pod's imageID is one of the repo digests the node holds for the tag
# `make images` loaded, and the binary's logged version equals that tag.
node_digests="$(docker exec "$node" crictl inspecti -o json "$IMAGE" 2>/dev/null \
  | python3 -I -c 'import json,sys; print(" ".join(json.load(sys.stdin)["status"]["repoDigests"]))' 2>/dev/null || true)"
log_version="$(k -n "$NS" logs "$pod" 2>/dev/null | python3 -I -c 'import json,sys; print({json.loads(l).get("version") for l in sys.stdin if l.startswith("{")})' 2>/dev/null || true)"
tag="${IMAGE##*:}"
if [[ "$job_state" == *Complete* && "$qos" == Guaranteed && -n "$pod_image_id" && " $node_digests " == *" $pod_image_id "* \
      && "$log_version" == "{'$tag'}" ]]; then
  report job PASS "Complete after $((end_s - start_s)) s on $node; QoS $qos; $IMAGE (imageID $pod_image_id, node repo digest of the tag); logged version $tag"
else
  report job FAIL "conditions '$job_state'; QoS '$qos'; imageID '$pod_image_id' vs node digests of $IMAGE '$node_digests'; logged versions $log_version vs '$tag'"
fi

# --- rate, dropped, records ----------------------------------------------------------------------------------------
summary_out="$(python3 -I - "$HOST_OUT" "$RATE_PER_S" "$TOLERANCE" "$RECORD_KEYS" 2>&1 <<'PY'
import gzip, json, sys
out, rate, tol = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
keys = json.load(open(sys.argv[4], encoding="utf-8"))
try:
    s = json.load(open(f"{out}/loadgen_summary.json", encoding="utf-8"))
except OSError as e:
    for name in ("rate", "dropped", "records"):
        print(f"{name}\tFAIL\tno summary: {e}")
    sys.exit(0)
m = s["measured_window"]
dev = (m["achieved_rate_per_s"] - rate) / rate
print(f"rate\t{'PASS' if abs(dev) <= tol else 'FAIL'}\tachieved {m['achieved_rate_per_s']:.2f} req/s over "
      f"[{m['start_s']:g}, {m['end_s']:g}) s ({dev:+.3%} vs {rate:g}; scheduled {m['scheduled']}, sent {m['sent']})")
ok = s["dropped_client_overload"] == 0 and s["sent"] == s["scheduled"] == s["dispatched"] and s["complete"]
print(f"dropped\t{'PASS' if ok else 'FAIL'}\tdropped client_overload {s['dropped_client_overload']}; scheduled "
      f"{s['scheduled']}, dispatched {s['dispatched']}, sent {s['sent']}; complete {s['complete']}")
n, bad = 0, 0
with gzip.open(f"{out}/requests.jsonl.gz", "rt", encoding="utf-8") as f:
    for line in f:
        n += 1
        if list(json.loads(line)) != keys:
            bad += 1
print(f"records\t{'PASS' if n == s['scheduled'] and bad == 0 else 'FAIL'}\t{n} lines, {bad} with other keys")
for g in s["gateways"]:
    print(f"#\tgateway {g['gateway_id']}: share {g['share']}, scheduled {g['scheduled']}, sent {g['sent']}, "
          f"achieved {g['achieved_rate_per_s']:.2f} req/s")
print(f"#\tstatuses {s['counts_by_status']}; errors {s['counts_by_err']}; send lag us p50/p99/max "
      f"{s['send_lag_p50_us']}/{s['send_lag_p99_us']}/{s['send_lag_max_us']} (reported only, no threshold yet); max in flight "
      f"{s['max_inflight_observed']}")
print(f"#\tversion {s['version']}; schedule_hash {s['schedule_hash']}; classes_hash {s['classes_hash']}; "
      f"t0_us {s['t0_us']}")
PY
)" || summary_out="rate	FAIL	summary script failed: ${summary_out//$'\n'/ }"
while IFS=$'\t' read -r name status detail; do
  if [[ "$name" == "#" ]]; then echo "  $status"; elif [[ -n "$name" ]]; then report "$name" "$status" "$detail"; fi
done <<<"$summary_out"

finish
