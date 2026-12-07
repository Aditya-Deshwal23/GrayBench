#!/usr/bin/env bash
# Mechanics smoke (not B0). No thresholds, intensities or seeds below set H1; D-027 is frozen.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
KUBECTL="$ROOT/.tools/bin/kubectl"
HELM="$ROOT/.tools/bin/helm"
CTX=kind-graybench
NS=graybench
EG_NS=envoy-gateway-system
DATA_DIR="$ROOT/.graybench-data"
SVC_REF="$ROOT/bin/image/svc.ref"
PICKER_REF="$ROOT/bin/image/picker.ref" # the chart deploys the picker since P-M5.1
LOADGEN_REF="$ROOT/bin/image/loadgen.ref"
CHART="$ROOT/deploy/helm/graybench"
TEMPLATE="$ROOT/deploy/testbed/templates/loadgen-job.yaml"
REPORT="$ROOT/tools/it/faults_smoke_report.py"
NAME=faults_smoke
RATE=80
DURATION=60
RUN_PREFIX="it-faults-$(date -u +%Y%m%dt%H%M%Sz)"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/graybench-faults.XXXXXX")"
PF_PID=""
TOXI_PID=""
RESTORED=0

k() { "$KUBECTL" --context "$CTX" --request-timeout=10s "$@"; }
cleanup() {
  if [[ -n "$PF_PID" ]]; then kill "$PF_PID" 2>/dev/null || true; wait "$PF_PID" 2>/dev/null || true; fi
  if [[ -n "$TOXI_PID" ]]; then kill "$TOXI_PID" 2>/dev/null || true; wait "$TOXI_PID" 2>/dev/null || true; fi
  if [[ "$RESTORED" == 0 ]]; then
    "$HELM" upgrade --install graybench "$CHART" --kube-context "$CTX" -n "$NS" \
      -f "$CHART/values-testbed.yaml" --set-file classesYaml="$ROOT/deploy/classes.yaml" \
      --set images.svc="$SVC_IMAGE" --set imageIDs.svc="$SVC_IMAGE_ID" \
      --set images.picker="$PICKER_IMAGE" --set imageIDs.picker="$PICKER_IMAGE_ID" \
      --set-string "svc.feedback=off" --set-string "svc.runId=none" --wait --timeout 6m >/dev/null 2>&1 || true
  fi
  rm -rf "$TMP"
}
trap cleanup EXIT

[[ -x "$KUBECTL" && -x "$HELM" ]] || { echo "IT $NAME: FAIL tools missing"; exit 1; }
[[ -f "$SVC_REF" && -f "$LOADGEN_REF" ]] || { echo "IT $NAME: FAIL deploy-testbed first"; exit 1; }
read -r SVC_IMAGE SVC_IMAGE_ID <"$SVC_REF"
read -r PICKER_IMAGE PICKER_IMAGE_ID <"$PICKER_REF"
read -r LOADGEN_IMAGE _ <"$LOADGEN_REF"
k get --raw /readyz >/dev/null
TOKEN="$(k -n "$NS" get secret faultd-token -o jsonpath='{.data.token}' | python3 -I -c 'import sys,base64; print(base64.b64decode(sys.stdin.read()).decode("utf-8").strip())')"
[[ -n "$TOKEN" ]] || { echo "IT $NAME: FAIL faultd token unavailable"; exit 1; }

"$HELM" upgrade --install graybench "$CHART" --kube-context "$CTX" -n "$NS" \
  -f "$CHART/values-testbed.yaml" --set-file classesYaml="$ROOT/deploy/classes.yaml" \
  --set images.svc="$SVC_IMAGE" --set imageIDs.svc="$SVC_IMAGE_ID" \
  --set images.picker="$PICKER_IMAGE" --set imageIDs.picker="$PICKER_IMAGE_ID" \
  --set-string "svc.feedback=log" --set-string "svc.runId=$RUN_PREFIX-initial" --wait --timeout 6m >/dev/null
k -n "$NS" rollout status deployment/svc --timeout=300s

POD="$(k -n "$NS" get pods -l app.kubernetes.io/name=svc -o jsonpath='{.items[0].metadata.name}')"
POD_UID="$(k -n "$NS" get pod "$POD" -o jsonpath='{.metadata.uid}')"
POD_RESTARTS_BEFORE="$(k -n "$NS" get pod "$POD" -o jsonpath='{.status.containerStatuses[?(@.name=="svc")].restartCount}')"
"$KUBECTL" --context "$CTX" --request-timeout=10s -n "$NS" port-forward --address 127.0.0.1 "pod/$POD" ":9091" >"$TMP/pf.log" 2>&1 &
PF_PID=$!
PORT=""
for _ in $(seq 1 30); do
  PORT="$(sed -n 's/^Forwarding from 127\.0\.0\.1:\([0-9][0-9]*\) -> 9091$/\1/p' "$TMP/pf.log" | head -n 1)"
  [[ -n "$PORT" ]] && break
  sleep 1
done
[[ -n "$PORT" ]] || { echo "IT $NAME: FAIL admin port-forward unavailable"; exit 1; }
ADMIN="http://127.0.0.1:$PORT"
"$KUBECTL" --context "$CTX" --request-timeout=10s -n "$NS" port-forward --address 127.0.0.1 "pod/$POD" ":8474" >"$TMP/toxi-pf.log" 2>&1 &
TOXI_PID=$!
TOXI_PORT=""
for _ in $(seq 1 30); do
  TOXI_PORT="$(sed -n 's/^Forwarding from 127\.0\.0\.1:\([0-9][0-9]*\) -> 8474$/\1/p' "$TMP/toxi-pf.log" | head -n 1)"
  [[ -n "$TOXI_PORT" ]] && break
  sleep 1
done

# 401 is a mechanics check, not a data intensity.
code="$(curl --silent --output /dev/null --write-out '%{http_code}' --max-time 2 "$ADMIN/v1/faults")"
[[ "$code" == 401 ]] || { echo "IT $NAME: FAIL unauthenticated status $code"; exit 1; }

k -n "$EG_NS" get pods >/dev/null 2>&1 || true
ENVOY_SELECTOR=gateway.envoyproxy.io/owning-gateway-name=graybench,gateway.envoyproxy.io/owning-gateway-namespace=graybench
k -n envoy-gateway-system get pods -l "$ENVOY_SELECTOR" -o json >"$TMP/envoy.json"
python3 -I - "$TMP/envoy.json" "$TMP/targets.json" <<'PY'
import json,sys
p=json.load(open(sys.argv[1],encoding="utf-8"))["items"]
ready=sorted((x for x in p if any(c["type"]=="Ready" and c["status"]=="True" for c in x.get("status",{}).get("conditions",[]))),key=lambda x:x["metadata"]["name"])
if len(ready)!=2: sys.exit("expected 2 ready Envoy pods")
json.dump([{"gateway_id":f"envoy-{i}","addr":f"{x['status']['podIP']}:10080","share":0.5} for i,x in enumerate(ready)],open(sys.argv[2],"w"))
PY

run_one() {
  local name="$1" seed="$2" fault="${3:-}"
  local slug="$(printf '%s' "$name" | tr '[:upper:]' '[:lower:]')"
  local run_id="$RUN_PREFIX-$slug"
  curl --fail --silent --show-error --max-time 2 -H "Authorization: Bearer $TOKEN" \
    -H 'Content-Type: application/json' -d "{\"run_id\":\"$run_id\"}" "$ADMIN/v1/run" >/dev/null
  python3 -I - "$TMP/targets.json" "$TMP/spec-$name.json" "$run_id" "$seed" <<'PY'
import json,sys
targets,out,run_id,seed=sys.argv[1:5]
json.dump({"run_id":run_id,"scenario":"faults-smoke","seed":int(seed),"classes_path":"/etc/graybench/run/classes.yaml","phases":[{"start_s":0,"rate_per_s":80.0}],"duration_s":60.0,"warmup_s":0,"targets":json.load(open(targets)),"host_header":"graybench.test","max_inflight":4096,"out_dir":f"/graybench-data/{run_id}"},open(out,"w"))
PY
  k -n "$NS" create configmap "loadgen-$run_id" --from-file=spec.json="$TMP/spec-$name.json" \
    --from-file=classes.yaml="$ROOT/deploy/classes.yaml" >/dev/null
  sed -e "s|__JOB_NAME__|loadgen-$run_id|g" -e "s|__RUN_ID__|$run_id|g" \
    -e "s|__LOADGEN_CPU__|250m|g" -e "s|__IMAGE__|$LOADGEN_IMAGE|g" -e "s|__DEADLINE_S__|185|g" \
    "$TEMPLATE" >"$TMP/job-$name.yaml"
  k apply -f "$TMP/job-$name.yaml" >/dev/null
  sleep 10
  if [[ -n "$fault" ]]; then
    if [[ "$fault" == "F-DEP" ]]; then
      BODY='{"params":{"base_delay_ms":257},"ramp_ms":300,"max_duration_ms":120000}'
    else
      BODY='{"params":{},"ramp_ms":300,"max_duration_ms":120000}'
    fi
    code="$(curl --silent --output "$TMP/start-$name.json" --write-out '%{http_code}' --max-time 2 \
      -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d "$BODY" \
      "$ADMIN/v1/faults/$fault/start")"
    [[ "$code" == 200 ]] || { echo "IT $NAME: FAIL $fault start HTTP $code"; exit 1; }
  fi
  for _ in $(seq 1 80); do
    state="$(k -n "$NS" get job "loadgen-$run_id" -o jsonpath='{range .status.conditions[?(@.status=="True")]}{.type}{" "}{end}' 2>/dev/null || true)"
    [[ "$state" == *Complete* || "$state" == *Failed* ]] && break
    sleep 1
  done
  [[ "$state" == *Complete* ]] || { echo "IT $NAME: FAIL loadgen $name state '$state'"; exit 1; }
  if [[ -n "$fault" ]]; then
    code="$(curl --silent --output /dev/null --write-out '%{http_code}' --max-time 2 \
      -H "Authorization: Bearer $TOKEN" -X POST "$ADMIN/v1/faults/$fault/stop")"
    [[ "$code" == 200 ]] || { echo "IT $NAME: FAIL $fault stop HTTP $code"; exit 1; }
  fi
  sleep 10
  k -n "$NS" delete job "loadgen-$run_id" --ignore-not-found --cascade=foreground --wait=true --timeout=120s >/dev/null
  k -n "$NS" delete configmap "loadgen-$run_id" --ignore-not-found >/dev/null
}

run_one no-fault 91130 ""
run_one F-CPU 91131 F-CPU
run_one F-POOL 91132 F-POOL
run_one F-LOCK 91133 F-LOCK
run_one F-DEP 91134 F-DEP
run_one F-CACHE 91135 F-CACHE
run_one F-MEM 91136 F-MEM

curl --fail --silent --show-error --max-time 2 -H "Authorization: Bearer $TOKEN" "$ADMIN/v1/faults" >"$TMP/status.json"
python3 -I - "$TMP/status.json" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
if any(v.get("running") for v in d.values()):
    sys.exit("running fault remains")
PY
[[ -n "$TOXI_PORT" ]] || { echo "IT $NAME: FAIL Toxiproxy port-forward unavailable"; exit 1; }
TOXICS="$(curl --fail --silent --show-error --max-time 2 "http://127.0.0.1:$TOXI_PORT/proxies/dep/toxics")"
[[ "$TOXICS" == "[]" || -z "$TOXICS" ]] || { echo "IT $NAME: FAIL Toxiproxy toxics remain: $TOXICS"; exit 1; }
PG_POD="$(k -n "$NS" get pod -l app.kubernetes.io/name=postgres -o jsonpath='{.items[0].metadata.name}')"
IDLE_TX="$(k -n "$NS" exec "$PG_POD" -- psql -U graybench -d graybench -Atc "SELECT count(*) FROM pg_stat_activity WHERE state='idle in transaction';")"
[[ "$IDLE_TX" == "0" ]] || { echo "IT $NAME: FAIL $IDLE_TX idle-in-transaction sessions remain"; exit 1; }
POD_RESTARTS_AFTER="$(k -n "$NS" get pod "$POD" -o jsonpath='{.status.containerStatuses[?(@.name=="svc")].restartCount}')"
[[ "$POD_RESTARTS_BEFORE" == "$POD_RESTARTS_AFTER" ]] || { echo "IT $NAME: FAIL svc restart count changed"; exit 1; }
"$HELM" upgrade --install graybench "$CHART" --kube-context "$CTX" -n "$NS" \
  -f "$CHART/values-testbed.yaml" --set-file classesYaml="$ROOT/deploy/classes.yaml" \
  --set images.svc="$SVC_IMAGE" --set imageIDs.svc="$SVC_IMAGE_ID" \
  --set images.picker="$PICKER_IMAGE" --set imageIDs.picker="$PICKER_IMAGE_ID" \
  --set-string "svc.feedback=off" --set-string "svc.runId=none" --wait --timeout 6m >/dev/null
k -n "$NS" rollout status deployment/svc --timeout=300s
RESTORED=1

python3 -I "$REPORT" "$DATA_DIR" "$RUN_PREFIX" "$POD" "$POD_UID"
echo "IT $NAME: PASS mechanics (smoke, not B0)"
