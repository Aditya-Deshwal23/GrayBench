#!/usr/bin/env bash
# Brings up the GrayBench testbed infrastructure. Idempotent: every step checks or converges
# existing state, so running it again on a healthy cluster changes nothing.
#
# Creates: kind cluster "graybench", Envoy Gateway (pinned), namespace graybench, Secret
# graybench/postgres-auth (password + dsn), GatewayClass/Gateway. The workloads (svc with its Toxiproxy
# sidecar, depstub, PostgreSQL, migration Job) and the generated routes come from `make deploy-testbed`
# (tools/deploy-testbed.sh, Helm chart deploy/helm/graybench; P-M1.3).
#
# Run data (P-M1.1, deploy/TESTBED.md): the host folder <repo>/.graybench-data (git-ignored staging area) is
# mounted at /graybench-data on both workers. deploy/kind/cluster.yaml is a template with the placeholder
# __GRAYBENCH_DATA_HOSTPATH__; it is rendered into a temporary file (removed on exit) because kind needs an
# absolute hostPath. kind-down never touches .graybench-data.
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
TEMPLATE="$ROOT/deploy/kind/cluster.yaml"
DATA_DIR="$ROOT/.graybench-data"
DATA_MOUNT=/graybench-data

k() { "$KUBECTL" --context "$CTX" "$@"; }

for t in "$KIND" "$KUBECTL" "$HELM"; do
  [[ -x "$t" ]] || { echo "missing $t — run: make tools" >&2; exit 1; }
done
docker info >/dev/null 2>&1 || { echo "Docker is not running — start Docker Desktop first" >&2; exit 1; }

echo "== run-data folder"
# The path goes into YAML between double quotes: refuse characters that would break it.
case "$DATA_DIR" in
  *'"'*|*'\'*|*$'\n'*) echo "unsupported characters in $DATA_DIR" >&2; exit 1 ;;
esac
mkdir -p "$DATA_DIR"
echo "host $DATA_DIR -> node $DATA_MOUNT (workers)"

echo "== cluster"
if "$KIND" get clusters 2>/dev/null | grep -qx "$CLUSTER"; then
  echo "kind cluster '$CLUSTER' already exists"
  # An existing cluster must already carry the run-data mount on every worker (kind cannot add mounts later).
  workers="$(docker ps -a --filter "label=io.x-k8s.kind.cluster=$CLUSTER" --filter "label=io.x-k8s.kind.role=worker" \
    --format '{{.Names}}' | sort)"
  [[ -n "$workers" ]] || { echo "no worker nodes found for '$CLUSTER' — recreate: make kind-down && make kind-up" >&2; exit 1; }
  for w in $workers; do
    src="$(docker inspect "$w" --format "{{range .Mounts}}{{if eq .Destination \"$DATA_MOUNT\"}}{{.Source}}{{end}}{{end}}")"
    # Docker Desktop on macOS reports a host bind source with the prefix /host_mnt.
    if [[ "$src" != "$DATA_DIR" && "$src" != "/host_mnt$DATA_DIR" ]]; then
      echo "worker $w has no run-data mount $DATA_DIR -> $DATA_MOUNT (found: '${src:-none}')" >&2
      echo "recreate: make kind-down && make kind-up" >&2
      exit 1
    fi
    echo "worker $w: $src -> $DATA_MOUNT"
  done
else
  rendered="$(mktemp "${TMPDIR:-/tmp}/graybench-kind.XXXXXX")"
  trap 'rm -f "$rendered"' EXIT
  python3 -I -c '
import sys
template, data_dir, out = sys.argv[1:4]
text = open(template, encoding="utf-8").read()
placeholder = "__GRAYBENCH_DATA_HOSTPATH__"
if text.count(placeholder) != 2:
    sys.exit(f"{template}: expected the placeholder twice (one per worker), found {text.count(placeholder)}")
open(out, "w", encoding="utf-8").write(text.replace(placeholder, data_dir))
' "$TEMPLATE" "$DATA_DIR" "$rendered"
  "$KIND" create cluster --config "$rendered"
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
k apply -f "$ROOT/deploy/testbed/00-namespace.yaml"
if k -n "$NS" get secret postgres-auth >/dev/null 2>&1; then
  echo "secret $NS/postgres-auth already exists (kept)"
else
  pw="$(openssl rand -hex 24)"
  k -n "$NS" create secret generic postgres-auth --from-literal=password="$pw" \
    --from-literal=dsn="postgres://graybench:$pw@postgres.$NS.svc:5432/graybench?sslmode=disable"
  unset pw
fi
if k -n "$NS" get secret faultd-token >/dev/null 2>&1; then
  echo "secret $NS/faultd-token already exists (kept)"
else
  token="$(openssl rand -hex 32)"
  k -n "$NS" create secret generic faultd-token --from-literal=token="$token"
  unset token
fi

echo "== manifests"
# Only the files directly in deploy/testbed/ (namespace, Gateway); templates/ is filled in by the ITs and the runner.
k apply -f "$ROOT/deploy/testbed/"

echo "== waiting for readiness"
k -n "$NS" wait --for=condition=Programmed gateway/graybench --timeout=300s
# Programmed does not wait for every Envoy replica; wait for the whole Envoy Deployment (2 replicas, P-M1.1).
k -n "$EG_NS" rollout status deployment \
  -l gateway.envoyproxy.io/owning-gateway-name=graybench,gateway.envoyproxy.io/owning-gateway-namespace="$NS" --timeout=300s

echo "up: done"
