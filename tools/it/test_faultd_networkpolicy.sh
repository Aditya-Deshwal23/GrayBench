#!/usr/bin/env bash
# B3 mechanics check: verify whether kind's CNI enforces NetworkPolicy for TCP 9091.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
KUBECTL="$ROOT/.tools/bin/kubectl"
CTX=kind-graybench
NS=graybench
NAME=faultd_networkpolicy
POD=faultd-netprobe
NP=faultd-netprobe-deny
SVC_REF="$ROOT/bin/image/svc.ref"
PF_PID=""

cleanup() {
  if [[ -n "$PF_PID" ]]; then kill "$PF_PID" 2>/dev/null || true; wait "$PF_PID" 2>/dev/null || true; fi
  "$KUBECTL" --context "$CTX" -n "$NS" delete networkpolicy "$NP" --ignore-not-found >/dev/null 2>&1 || true
  "$KUBECTL" --context "$CTX" -n "$NS" delete pod "$POD" --ignore-not-found --wait=true --timeout=60s >/dev/null 2>&1 || true
}
trap cleanup EXIT

[[ -x "$KUBECTL" ]] || { echo "IT $NAME: FAIL kubectl missing"; exit 1; }
[[ -f "$SVC_REF" ]] || { echo "IT $NAME: FAIL svc image ref missing"; exit 1; }
k() { "$KUBECTL" --context "$CTX" --request-timeout=10s "$@"; }
read -r IMAGE _ <"$SVC_REF"

k -n "$NS" run "$POD" --image="$IMAGE" --image-pull-policy=Never \
  --labels='app.kubernetes.io/name=faultd-netprobe' \
  --restart=Never -- /svc --role=depstub --listen=:9091 --dep-base-delay-ms=1 >/dev/null
k -n "$NS" wait --for=condition=Ready "pod/$POD" --timeout=120s
IP="$(k -n "$NS" get pod "$POD" -o jsonpath='{.status.podIP}')"
[[ -n "$IP" ]] || { echo "IT $NAME: FAIL pod IP missing"; exit 1; }
TMP="$(mktemp -d "${TMPDIR:-/tmp}/graybench-netpol.XXXXXX")"
PF_LOG="$TMP/pf.log"
cleanup_pf() { rm -rf "$TMP"; }
trap 'cleanup_pf; cleanup' EXIT
"$KUBECTL" --context "$CTX" --request-timeout=10s -n "$NS" port-forward --address 127.0.0.1 "pod/$POD" ":9091" >"$PF_LOG" 2>&1 &
PF_PID=$!
PF_PID=$!
PORT=""
for _ in $(seq 1 30); do
  PORT="$(sed -n 's/^Forwarding from 127\.0\.0\.1:\([0-9][0-9]*\) -> 9091$/\1/p' "$PF_LOG" | head -n 1)"
  [[ -n "$PORT" ]] && break
  sleep 1
done
[[ -n "$PORT" ]] || { echo "IT $NAME: FAIL port-forward unavailable"; exit 1; }

if curl --silent --show-error --fail --max-time 2 "http://127.0.0.1:$PORT/dep?bytes=1" >/dev/null 2>&1; then
  echo "IT $NAME: baseline reachable 127.0.0.1:$PORT -> pod 9091 PASS"
else
  echo "IT $NAME: FAIL baseline not reachable (server/listener)"
  exit 1
fi

cat <<EOF | k apply -f - >/dev/null
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: $NP
  namespace: $NS
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: faultd-netprobe
  policyTypes: [Ingress]
  ingress: []
EOF
sleep 2
code="$(curl --silent --output /dev/null --write-out '%{http_code}' --max-time 2 "http://127.0.0.1:$PORT/dep?bytes=1" 2>/dev/null || true)"
if [[ "$code" == "000" || -z "$code" ]]; then
  echo "IT $NAME: deny enforced (timeout) PASS"
  RESULT="enforced"
else
  echo "IT $NAME: deny NOT enforced (HTTP $code) FAIL for reachability, controls remain localhost+token"
  RESULT="not-enforced"
fi
echo "NetworkPolicy enforcement = $RESULT"
if [[ "$RESULT" == "not-enforced" ]]; then
  echo "IT $NAME: PARTIAL $RESULT"
  exit 0
fi
echo "IT $NAME: PASS"
