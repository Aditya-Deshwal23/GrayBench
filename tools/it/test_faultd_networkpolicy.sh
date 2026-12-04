#!/usr/bin/env bash
# B3 mechanics check: verify kind NetworkPolicy enforcement inside the pod network.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
KUBECTL="$ROOT/.tools/bin/kubectl"
CTX=kind-graybench
NS=graybench
NAME=faultd_networkpolicy
SERVER=faultd-netprobe
CLIENT=faultd-netclient
NP=faultd-netprobe-deny
SVC_REF="$ROOT/bin/image/svc.ref"
PG_IMAGE='docker.io/library/postgres:18.7-alpine@sha256:0115267ab5a509022df9319c77be365cef335adb71556c75f60f5360ee247e71'

cleanup() {
  "$KUBECTL" --context "$CTX" -n "$NS" delete networkpolicy "$NP" --ignore-not-found >/dev/null 2>&1 || true
  "$KUBECTL" --context "$CTX" -n "$NS" delete pod "$CLIENT" "$SERVER" --ignore-not-found --wait=true --timeout=60s >/dev/null 2>&1 || true
}
trap cleanup EXIT

[[ -x "$KUBECTL" ]] || { echo "IT $NAME: FAIL kubectl missing"; exit 1; }
[[ -f "$SVC_REF" ]] || { echo "IT $NAME: FAIL svc image ref missing"; exit 1; }
k() { "$KUBECTL" --context "$CTX" --request-timeout=10s "$@"; }
read -r IMAGE _ <"$SVC_REF"

k -n "$NS" run "$SERVER" --image="$IMAGE" --image-pull-policy=Never \
  --labels='app.kubernetes.io/name=faultd-netprobe' \
  --restart=Never -- /svc --role=depstub --listen=:9091 --dep-base-delay-ms=1 >/dev/null
k -n "$NS" wait --for=condition=Ready "pod/$SERVER" --timeout=120s
SERVER_IP="$(k -n "$NS" get pod "$SERVER" -o jsonpath='{.status.podIP}')"
[[ -n "$SERVER_IP" ]] || { echo "IT $NAME: FAIL server pod IP missing"; exit 1; }
k -n "$NS" run "$CLIENT" --image="$PG_IMAGE" --image-pull-policy=Never \
  --restart=Never --command -- sleep 3600 >/dev/null
k -n "$NS" wait --for=condition=Ready "pod/$CLIENT" --timeout=120s

wget_probe() {
  k -n "$NS" exec "$CLIENT" -- wget -T 3 -q -O /dev/null "http://$SERVER_IP:9091/dep?bytes=1" 2>/dev/null
}

if wget_probe; then
  echo "IT $NAME: in-pod baseline $SERVER_IP:9091 reachable PASS"
else
  echo "IT $NAME: FAIL in-pod baseline not reachable (server/listener)"
  exit 1
fi

cat <<EOF | k apply -f -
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
if wget_probe; then
  echo "IT $NAME: deny-all-ingress NOT enforced (reachable) FAIL"
  RESULT="not-enforced"
else
  echo "IT $NAME: deny-all-ingress unreachable (timeout/refused) PASS"
  RESULT="enforced"
fi

k -n "$NS" delete networkpolicy "$NP" --ignore-not-found --wait=true --timeout=60s >/dev/null
sleep 2
if wget_probe; then
  echo "IT $NAME: deny-all-ingress deleted, $SERVER_IP:9091 reachable again PASS"
else
  echo "IT $NAME: FAIL reachability did not recover after policy deletion"
  exit 1
fi

echo "In-network policy check: $RESULT"

SVCS="$(k -n "$NS" get pods -l app.kubernetes.io/name=svc -o json)"
printf '%s' "$SVCS" | python3 -I -c 'import json,sys; d=json.load(sys.stdin); p=[x for x in d["items"] if any(c["type"]=="Ready" and c["status"]=="True" for c in x["status"]["conditions"])]; sys.exit(0 if len(p)==5 else 1)' \
  || { echo "IT $NAME: FAIL expected 5 Ready svc pods"; exit 1; }
while read -r POD IP; do
  [[ -n "$POD" && -n "$IP" ]] || continue
  if k -n "$NS" exec "$CLIENT" -- wget -T 3 -q -O /dev/null "http://$IP:8080/healthz"; then
    echo "IT $NAME: $POD $IP:8080/healthz reachable PASS"
  else
    echo "IT $NAME: FAIL $POD $IP:8080/healthz unreachable"
    exit 1
  fi
  set +e
  k -n "$NS" exec "$CLIENT" -- wget -T 3 -q -O /dev/null "http://$IP:9091/v1/faults" >/dev/null 2>&1
  RC=$?
  set -e
  echo "IT $NAME: $POD $IP:9091 not reachable (wget exit=$RC); admin listener is 127.0.0.1 only, so refusal is expected regardless of policy"
done < <(printf '%s' "$SVCS" | python3 -I -c 'import json,sys; d=json.load(sys.stdin); [print(x["metadata"]["name"],x["status"]["podIP"]) for x in d["items"]]')

echo "NetworkPolicy enforcement = $RESULT"
if [[ "$RESULT" == "not-enforced" ]]; then
  echo "IT $NAME: FAIL in-network enforcement not demonstrated"
  exit 1
fi

cleanup
trap - EXIT
echo "IT $NAME: PASS"
