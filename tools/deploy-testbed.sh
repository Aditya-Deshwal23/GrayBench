#!/usr/bin/env bash
# Deploys the GrayBench testbed workloads onto the kind cluster (P-M1.3; `make deploy-testbed` runs `make images`
# first). Idempotent:
#   1. Secret graybench/postgres-auth has keys password (random, generated here once) and dsn (built from it);
#      nothing secret is printed or written to disk.
#   2. Objects that tools/kind-up.sh applied before P-M1.3 (Deployments/Services postgres and toxiproxy, not owned by
#      Helm) are deleted: Postgres now comes from the chart and Toxiproxy is a sidecar per svc pod (W9).
#   3. helm upgrade --install graybench deploy/helm/graybench, profile testbed (values-testbed.yaml), classes.yaml via
#      --set-file, the svc and picker images from bin/image/{svc,picker}.ref; --wait, so the migration Job
#      (post-install/upgrade hook) has completed when helm returns. The namespaces (graybench, graybench-system for the
#      picker, P-M5.1) are applied first from deploy/testbed/00-namespace.yaml. The picker changes no routing.
#   4. Routes: `graybench routes render` | kubectl apply; waits until every HTTPRoute is Accepted with ResolvedRefs
#      and the ClientTrafficPolicy is Accepted.
# Needs `make kind-up` (cluster, Envoy Gateway, namespace, Gateway) and `make images`.
# TESTBED_PROFILE (P-M1.7c, D-053): empty = budget v2 for 8-CPU hosts (values-testbed.yaml only); m4 = also
# values-testbed-m4.yaml (4-CPU profile M4: budget v3 + calibration v3, deploy/TESTBED.md §12). Running this script
# directly (not through `make deploy-testbed`) deploys the images already in bin/image/*.ref without rebuilding.
# TESTBED_CALIBRATION (P-OPS1a, D-054): "<list base rows> <search base iters> <depstub delay ms>" overrides only the
# three calibration constants (helm --set calibration.*), for calibration runs on a new host without editing a tracked
# values file; empty = the values files. Nothing else (no CPU or memory value) can be set this way.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
KUBECTL="$ROOT/.tools/bin/kubectl"
HELM="$ROOT/.tools/bin/helm"
PY="$ROOT/.venv/bin/python"
CTX=kind-graybench
NS=graybench
CHART="$ROOT/deploy/helm/graybench"
REF_FILE="$ROOT/bin/image/svc.ref"
PICKER_REF_FILE="$ROOT/bin/image/picker.ref"

k() { "$KUBECTL" --context "$CTX" "$@"; }

for t in "$KUBECTL" "$HELM" "$PY"; do
  [[ -x "$t" ]] || { echo "missing $t — run: make tools (and create .venv)" >&2; exit 1; }
done
for f in "$REF_FILE" "$PICKER_REF_FILE"; do
  [[ -f "$f" ]] || { echo "missing $f — run: make images" >&2; exit 1; }
done
k get --raw /readyz >/dev/null 2>&1 || { echo "cluster '$CTX' not reachable — run: make kind-up" >&2; exit 1; }
k get namespace "$NS" >/dev/null || { echo "namespace $NS missing — run: make kind-up" >&2; exit 1; }
read -r IMAGE IMAGE_ID <"$REF_FILE"
PROFILE_ARGS=()
case "${TESTBED_PROFILE:-}" in
  "") ;;
  m4) PROFILE_ARGS=(-f "$CHART/values-testbed-m4.yaml") ;;
  *) echo "TESTBED_PROFILE must be empty or m4, not '$TESTBED_PROFILE'" >&2; exit 2 ;;
esac
read -r PICKER_IMAGE PICKER_IMAGE_ID <"$PICKER_REF_FILE"
CAL_ARGS=()
if [[ -n "${TESTBED_CALIBRATION:-}" ]]; then
  read -r cal_rows cal_iters cal_delay cal_extra <<<"$TESTBED_CALIBRATION"
  for v in "${cal_rows:-}" "${cal_iters:-}" "${cal_delay:-}"; do
    [[ "$v" =~ ^[1-9][0-9]*$ ]] || { echo "TESTBED_CALIBRATION must be three positive integers: '$TESTBED_CALIBRATION'" >&2; exit 2; }
  done
  [[ -z "${cal_extra:-}" ]] || { echo "TESTBED_CALIBRATION must be three positive integers: '$TESTBED_CALIBRATION'" >&2; exit 2; }
  CAL_ARGS=(--set calibration.listBaseRows="$cal_rows" --set calibration.searchBaseIters="$cal_iters"
    --set calibration.depBaseDelayMs="$cal_delay")
fi

echo "== namespaces"
k apply -f "$ROOT/deploy/testbed/00-namespace.yaml"

echo "== secret $NS/postgres-auth"
dsn_for() { printf 'postgres://graybench:%s@postgres.%s.svc:5432/graybench?sslmode=disable' "$1" "$NS"; }
if ! k -n "$NS" get secret postgres-auth >/dev/null 2>&1; then
  pw="$(openssl rand -hex 24)"
  k -n "$NS" create secret generic postgres-auth --from-literal=password="$pw" --from-literal=dsn="$(dsn_for "$pw")" \
    >/dev/null
  unset pw
  echo "created (password + dsn)"
elif [[ -z "$(k -n "$NS" get secret postgres-auth -o jsonpath='{.data.dsn}')" ]]; then
  pw="$(k -n "$NS" get secret postgres-auth -o jsonpath='{.data.password}' | base64 -d)"
  [[ "$pw" =~ ^[0-9a-f]+$ ]] || { echo "postgres-auth password is not hex; recreate the secret" >&2; exit 1; }
  dsn_b64="$(dsn_for "$pw" | base64 | tr -d '\n')"
  k -n "$NS" patch secret postgres-auth --type merge -p "{\"data\":{\"dsn\":\"$dsn_b64\"}}" >/dev/null
  unset pw dsn_b64
  echo "added key dsn (password kept)"
else
  echo "exists with password and dsn (kept)"
fi
k -n "$NS" label secret postgres-auth app.kubernetes.io/part-of=graybench app.kubernetes.io/managed-by=graybench \
  --overwrite >/dev/null

echo "== objects from before P-M1.3 (not owned by Helm)"
for obj in deployment/postgres service/postgres deployment/toxiproxy service/toxiproxy; do
  if k -n "$NS" get "$obj" >/dev/null 2>&1; then
    owner="$(k -n "$NS" get "$obj" -o jsonpath='{.metadata.annotations.meta\.helm\.sh/release-name}')"
    if [[ -z "$owner" ]]; then
      k -n "$NS" delete "$obj" --wait=true --timeout=120s
    fi
  fi
done

echo "== helm upgrade --install graybench (profile testbed${TESTBED_PROFILE:+ + $TESTBED_PROFILE}${TESTBED_CALIBRATION:+, calibration $TESTBED_CALIBRATION}, svc $IMAGE, picker $PICKER_IMAGE)"
"$HELM" upgrade --install graybench "$CHART" --kube-context "$CTX" -n "$NS" \
  -f "$CHART/values-testbed.yaml" ${PROFILE_ARGS[@]+"${PROFILE_ARGS[@]}"} \
  --set-file classesYaml="$ROOT/deploy/classes.yaml" \
  --set images.svc="$IMAGE" --set imageIDs.svc="$IMAGE_ID" \
  --set images.picker="$PICKER_IMAGE" --set imageIDs.picker="$PICKER_IMAGE_ID" \
  ${CAL_ARGS[@]+"${CAL_ARGS[@]}"} \
  --wait --timeout 6m
k -n "$NS" rollout status deployment/svc --timeout=300s
k -n graybench-system rollout status deployment/picker --timeout=300s
k -n "$NS" rollout status deployment/depstub --timeout=300s
echo "-- migration Job log"
k -n "$NS" logs job/postgres-migrate | sed 's/^/  /'

echo "== routes (graybench routes render)"
"$PY" -m graybench_runner routes render --classes "$ROOT/deploy/classes.yaml" | k apply -f -
for r in $(k -n "$NS" get httproutes -l app.kubernetes.io/managed-by=graybench -o name); do
  for cond in Accepted ResolvedRefs; do
    k -n "$NS" wait "$r" --timeout=120s \
      --for=jsonpath="{.status.parents[0].conditions[?(@.type==\"$cond\")].status}"=True >/dev/null
  done
  echo "$r: Accepted, ResolvedRefs"
done
k -n "$NS" wait clienttrafficpolicy/graybench-early-header-removal --timeout=120s \
  --for=jsonpath='{.status.ancestors[0].conditions[?(@.type=="Accepted")].status}'=True >/dev/null
echo "clienttrafficpolicy/graybench-early-header-removal: Accepted"

echo "deploy-testbed: done"
