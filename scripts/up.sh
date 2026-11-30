#!/usr/bin/env bash
# Brings up the GrayBench testbed infrastructure. Idempotent: every step checks or converges
# existing state, so running it again on a healthy cluster changes nothing.
#
# Creates: kind cluster "graybench", Envoy Gateway (pinned), namespace graybench,
# GatewayClass/Gateway, PostgreSQL, Toxiproxy. Does NOT deploy the service or any HTTPRoute
# (class table and routes are not in the workspace yet).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TOOLS="$ROOT/.tools/bin"
KIND="$TOOLS/kind"
KUBECTL="$TOOLS/kubectl"
HELM="$TOOLS/helm"

CLUSTER=graybench
CTX="kind-$CLUSTER"
EG_VERSION=v1.9.4
EG_NS=envoy-gateway-system
NS=graybench

k() { "$KUBECTL" --context "$CTX" "$@"; }

for t in "$KIND" "$KUBECTL" "$HELM"; do
  [[ -x "$t" ]] || { echo "missing $t — run: make tools" >&2; exit 1; }
done
docker info >/dev/null 2>&1 || { echo "Docker is not running — start Docker Desktop first" >&2; exit 1; }

echo "== cluster"
if "$KIND" get clusters 2>/dev/null | grep -qx "$CLUSTER"; then
  echo "kind cluster '$CLUSTER' already exists"
else
  "$KIND" create cluster --config "$ROOT/deploy/kind/cluster.yaml"
fi
k wait --for=condition=Ready nodes --all --timeout=180s

echo "== envoy gateway $EG_VERSION"
# Skip helm when release "eg" is already deployed at the pinned chart version, so a re-run does
# not create a new (no-op) release revision.
current="$("$HELM" --kube-context "$CTX" list -n "$EG_NS" --filter '^eg$' --deployed -o json 2>/dev/null \
  | python3 -I -c 'import json,sys; r=json.load(sys.stdin); print(r[0]["chart"] if r else "")')"
if [[ "$current" == "gateway-helm-$EG_VERSION" ]]; then
  echo "helm release 'eg' already deployed with $current"
else
  "$HELM" upgrade --install eg oci://docker.io/envoyproxy/gateway-helm \
    --version "$EG_VERSION" -n "$EG_NS" --create-namespace \
    --kube-context "$CTX" --wait --timeout 5m
fi
k -n "$EG_NS" wait --for=condition=Available deployment/envoy-gateway --timeout=300s

echo "== namespace and postgres secret"
k apply -f "$ROOT/deploy/manifests/00-namespace.yaml"
if k -n "$NS" get secret postgres-auth >/dev/null 2>&1; then
  echo "secret $NS/postgres-auth already exists (kept)"
else
  k -n "$NS" create secret generic postgres-auth --from-literal=password="$(openssl rand -hex 24)"
fi

echo "== manifests"
k apply -f "$ROOT/deploy/manifests/"

echo "== waiting for readiness"
k -n "$NS" rollout status deployment/postgres --timeout=300s
k -n "$NS" rollout status deployment/toxiproxy --timeout=300s
k -n "$NS" wait --for=condition=Programmed gateway/graybench --timeout=300s

echo "up: done"
