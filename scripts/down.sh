#!/usr/bin/env bash
# Tears down the GrayBench testbed. Idempotent: does nothing if the cluster does not exist.
# Deletes only the kind cluster "graybench" (and everything in it); nothing else is touched.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
KIND="$ROOT/.tools/bin/kind"
CLUSTER=graybench

[[ -x "$KIND" ]] || { echo "missing $KIND — run: make tools" >&2; exit 1; }
docker info >/dev/null 2>&1 || { echo "Docker is not running — nothing to tear down from here" >&2; exit 1; }

if "$KIND" get clusters 2>/dev/null | grep -qx "$CLUSTER"; then
  "$KIND" delete cluster --name "$CLUSTER"
else
  echo "kind cluster '$CLUSTER' does not exist — nothing to do"
fi
echo "down: done"
