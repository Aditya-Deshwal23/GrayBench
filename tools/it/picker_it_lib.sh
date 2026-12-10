# Shared helpers for the P-M5.1 integration tests (sourced by tools/it/test_{config_dump,header_order,picker_echo}.sh;
# each test stays runnable alone). Development host only: results are functional (`PROXY` + `K8S-dev`, D-042).
#
# Every test applies the arm c3cg_pergw and rolls it back. Cleanup runs before the test's last line, so the last line
# is always "IT <name>: PASS|FAIL <details>"; an aborted test still rolls back from the EXIT trap and then prints FAIL.
# shellcheck shell=bash

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
KUBECTL="$ROOT/.tools/bin/kubectl"
HELM="$ROOT/.tools/bin/helm"
PY="$ROOT/.venv/bin/python"
CTX=kind-graybench
NS=graybench
PICKER_NS=graybench-system
EG_NS=envoy-gateway-system
DATA_DIR="$ROOT/.graybench-data"
CHART="$ROOT/deploy/helm/graybench"
REPORT="$ROOT/tools/it/picker_it_report.py"
ENVOY_SELECTOR=gateway.envoyproxy.io/owning-gateway-name=graybench,gateway.envoyproxy.io/owning-gateway-namespace=graybench
ARM=c3cg_pergw
HMAC_SECRET=graybench-it-hmac

HELM_CHANGED=0
ARM_APPLIED=0
SECRETS_CREATED=0
CLEANED=0
CLEANUP_OK=1
FINAL_PRINTED=0
declare -a PF_PIDS=()
declare -a EXTRA_CLEANUP=()
TMP="$(mktemp -d "${TMPDIR:-/tmp}/graybench-it.XXXXXX")"
chmod 700 "$TMP"

k() { "$KUBECTL" --context "$CTX" --request-timeout=15s "$@"; }
graybench() { "$PY" -m graybench_runner "$@"; }

# helm_testbed [--set …]: the deployed values (profile, host and experiment overlays of the current deploy record,
# read by preflight) with the current images plus the given settings (none = what `make deploy-testbed` deployed).
# Before 2026-12-10 this used values-testbed.yaml alone, i.e. the 8-CPU profile, which does not fit the Mac's 4-CPU
# profile M4: the upgrade and its cleanup then timed out and left IT-only volumes behind (tools/it/release_guard.py).
helm_testbed() {
  "$HELM" upgrade --install graybench "$CHART" --kube-context "$CTX" -n "$NS" \
    "${DEPLOYED_VALUES_ARGS[@]}" --set-file classesYaml="$ROOT/deploy/classes.yaml" \
    --set images.svc="$SVC_IMAGE" --set imageIDs.svc="$SVC_IMAGE_ID" \
    --set images.picker="$PICKER_IMAGE" --set imageIDs.picker="$PICKER_IMAGE_ID" \
    "$@" --wait --timeout 6m >/dev/null
  k -n "$NS" rollout status deployment/svc --timeout=300s >/dev/null
  k -n "$PICKER_NS" rollout status deployment/picker --timeout=300s >/dev/null
}

# pods_of <namespace> <app name>: names of that app's pods (for waiting until old pods are gone).
pods_of() { k -n "$1" get pods -l "app.kubernetes.io/name=$2" -o jsonpath='{.items[*].metadata.name}'; }

# wait_gone <namespace> <pod>…: the given pods have terminated (so their logs are flushed and closed).
wait_gone() {
  local ns="$1"; shift
  local p
  for p in "$@"; do k -n "$ns" wait --for=delete "pod/$p" --timeout=120s >/dev/null 2>&1 || true; done
}

preflight() {
  [[ -x "$KUBECTL" && -x "$HELM" && -x "$PY" ]] || { echo "IT $NAME: FAIL kubectl, helm or .venv missing"; exit 1; }
  for f in svc picker loadgen; do
    [[ -f "$ROOT/bin/image/$f.ref" ]] || { echo "IT $NAME: FAIL bin/image/$f.ref missing (make deploy-testbed)"; exit 1; }
  done
  read -r SVC_IMAGE SVC_IMAGE_ID <"$ROOT/bin/image/svc.ref"
  read -r PICKER_IMAGE PICKER_IMAGE_ID <"$ROOT/bin/image/picker.ref"
  read -r LOADGEN_IMAGE _ <"$ROOT/bin/image/loadgen.ref"
  local values_out line
  values_out="$("$PY" -I "$ROOT/tools/it/release_guard.py" deployed-values --root "$ROOT" 2>&1)" ||
    { echo "IT $NAME: FAIL $values_out"; exit 1; }
  DEPLOYED_VALUES_ARGS=()
  while IFS= read -r line; do DEPLOYED_VALUES_ARGS+=("$line"); done <<<"$values_out"
  k get --raw /readyz >/dev/null || { echo "IT $NAME: FAIL cluster '$CTX' not reachable (make kind-up)"; exit 1; }
  k -n "$PICKER_NS" rollout status deployment/picker --timeout=60s >/dev/null ||
    { echo "IT $NAME: FAIL picker not Ready (make deploy-testbed)"; exit 1; }
  [[ -d "$DATA_DIR" ]] || { echo "IT $NAME: FAIL no run-data folder (make kind-up)"; exit 1; }
}

# make_key: a per-run HMAC key (never written outside $TMP) as Secret graybench-it-hmac in both namespaces.
make_key() {
  KEY_FILE="$TMP/hmac.key"
  ( umask 077; openssl rand -hex 32 >"$KEY_FILE" )
  for n in "$NS" "$PICKER_NS"; do
    k -n "$n" delete secret "$HMAC_SECRET" --ignore-not-found >/dev/null
    k -n "$n" create secret generic "$HMAC_SECRET" --from-file=key="$KEY_FILE" >/dev/null
    k -n "$n" label secret "$HMAC_SECRET" app.kubernetes.io/part-of=graybench app.kubernetes.io/managed-by=graybench \
      >/dev/null
  done
  SECRETS_CREATED=1
}

apply_arm() {
  ARM_APPLIED=1
  graybench arms rollback >/dev/null
  graybench arms apply "$ARM" >"$OUT/arm-apply.json"
  echo "arm $ARM applied: $("$PY" -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print(len(d["applied"]), "objects, accepted =", d["accepted"])' "$OUT/arm-apply.json")"
  wait_converged
}

# wait_converged: "Accepted" is the controller's status; Envoy gets the change by xDS a little later (observed on
# 2026-12-07: one class cluster switched to override_host at once, the other three ~15 s later). Poll both replicas'
# config dumps (every 2 s, at most 120 s) until all four class routes carry their ext_proc filter and override_host.
wait_converged() {
  local start now pod ip all_ok
  start="$(date +%s)"
  while :; do
    all_ok=1
    while read -r pod ip; do
      if ! envoy_admin "$pod" "/config_dump" "$TMP/converge-$pod.json" ||
        ! "$PY" -I "$REPORT" config-dump "$TMP/converge-$pod.json" >/dev/null; then
        all_ok=0
      fi
    done < <(envoy_pods)
    now="$(date +%s)"
    if [[ "$all_ok" == 1 ]]; then
      echo "xDS converged on both Envoy replicas $((now - start)) s after Accepted"
      CONVERGE_S=$((now - start))
      return 0
    fi
    if (( now - start >= 120 )); then
      echo "xDS did not converge within 120 s" >&2
      return 1
    fi
    sleep 2
  done
}

# envoy_pods: "name ip" lines of the Ready Envoy pods (exactly 2 expected).
envoy_pods() {
  k -n "$EG_NS" get pods -l "$ENVOY_SELECTOR" -o json | "$PY" -I -c '
import json, sys
pods = json.load(sys.stdin)["items"]
ready = sorted((p for p in pods if not p["metadata"].get("deletionTimestamp") and any(
    c["type"] == "Ready" and c["status"] == "True" for c in p.get("status", {}).get("conditions", []))),
    key=lambda p: p["metadata"]["name"])
if len(ready) != 2:
    sys.exit(f"expected 2 Ready Envoy pods, found {len(ready)}")
for p in ready:
    print(p["metadata"]["name"], p["status"]["podIP"])'
}

# port_forward <namespace> <pod> <remote port>: starts kubectl port-forward and sets PF_PORT.
port_forward() {
  local log="$TMP/pf-$2-$3.log"
  k -n "$1" port-forward --address 127.0.0.1 "pod/$2" ":$3" >"$log" 2>&1 &
  PF_PIDS+=("$!")
  PF_PORT=""
  for _ in $(seq 1 50); do
    PF_PORT="$(sed -n "s/^Forwarding from 127\.0\.0\.1:\([0-9][0-9]*\) -> $3\$/\1/p" "$log" | head -n 1)"
    [[ -n "$PF_PORT" ]] && return 0
    sleep 0.2
  done
  echo "port-forward to $1/$2:$3 failed: $(cat "$log")" >&2
  return 1
}

stop_forwards() {
  local pid
  # ${a[@]+"${a[@]}"}: an empty array is an unbound variable under set -u in bash 3.2 (macOS /bin/bash).
  for pid in ${PF_PIDS[@]+"${PF_PIDS[@]}"}; do kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; done
  PF_PIDS=()
}

# envoy_admin <pod> <path> <out file>: GET on the Envoy admin interface (127.0.0.1:19000 inside the pod).
envoy_admin() {
  port_forward "$EG_NS" "$1" 19000 || return 1
  curl --fail --silent --show-error --max-time 10 "http://127.0.0.1:$PF_PORT$2" -o "$3"
  stop_forwards
}

cleanup() {
  [[ "$CLEANED" == 1 ]] && return 0
  CLEANED=1
  stop_forwards
  local c
  for c in ${EXTRA_CLEANUP[@]+"${EXTRA_CLEANUP[@]}"}; do eval "$c" >/dev/null 2>&1 || true; done
  if [[ "$ARM_APPLIED" == 1 ]]; then
    if graybench arms rollback >"$TMP/rollback.json" 2>"$TMP/rollback.err"; then
      echo "cleanup: arm rolled back; baseline verified (no arm objects; Gateway and HTTPRoutes Accepted/ResolvedRefs)"
    else
      echo "cleanup: arm rollback FAILED: $(cat "$TMP/rollback.err")"
      CLEANUP_OK=0
    fi
  fi
  if [[ "$HELM_CHANGED" == 1 ]]; then
    local old_svc old_picker
    old_svc="$(pods_of "$NS" svc)"
    old_picker="$(pods_of "$PICKER_NS" picker)"
    if helm_testbed; then
      # shellcheck disable=SC2086
      wait_gone "$NS" $old_svc
      # shellcheck disable=SC2086
      wait_gone "$PICKER_NS" $old_picker
      echo "cleanup: testbed defaults restored (picker and svc debug logs off; old pods terminated, logs closed)"
    else
      echo "cleanup: restoring testbed defaults FAILED"
      CLEANUP_OK=0
    fi
  fi
  if [[ "$SECRETS_CREATED" == 1 ]]; then
    for n in "$NS" "$PICKER_NS"; do k -n "$n" delete secret "$HMAC_SECRET" --ignore-not-found >/dev/null || true; done
  fi
  rm -rf "$TMP"
}

on_exit() {
  local rc=$?
  cleanup
  if [[ "$FINAL_PRINTED" == 0 ]]; then
    echo "IT $NAME: FAIL aborted (exit $rc) before the result; see the output above"
  fi
}

# finish PASS|FAIL <details>: cleanup first, then the last line.
finish() {
  local status="$1"; shift
  cleanup
  [[ "$CLEANUP_OK" == 1 ]] || status=FAIL
  FINAL_PRINTED=1
  echo "IT $NAME: $status $*"
  [[ "$status" == PASS ]]
}
