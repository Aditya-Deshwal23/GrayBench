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
# TESTBED_HOST (P-OPS1b, D-058 (b)): host calibration lives in tracked files: with TESTBED_PROFILE=m4 the overlay
# values-testbed-m4.yaml holds budget v3 only and values-host-<TESTBED_HOST>.yaml the host's calibration (mac-m5,
# cs-epyc7763). TESTBED_PROFILE=m4 without TESTBED_HOST is refused, and TESTBED_HOST without TESTBED_PROFILE=m4 too.
# TESTBED_CALIBRATION stays for calibration work only: it marks the deploy "calibration-only" in its record.
# TESTBED_EXPERIMENT (P-M2.3b, D-064): empty = none; b0 = also values-exp-b0.yaml (Gate B0's configuration: svc
# receipts logged, svc.feedback=log with the deploy run ID b0-idle), applied last. A tracked values file, recorded with
# its SHA-256 in the deploy record like the others; not an override.
# Deploy record (D-058 (c)): after a successful deploy, tools/it/deploy_record.py writes profile, host, values files
# with SHA-256, env overrides, image refs, git HEAD and dirty flag, helm revision and time to
# .graybench-data/deploy-records/ (deploy-<UTC>.json and latest.json).
# TESTBED_RENDER=1: print `helm template` for the selected profile, host and calibration (the images of bin/image/*.ref,
# placeholders if absent) and exit; no cluster access, no record (rendering proofs, make lint).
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

VALUES_FILES=("$CHART/values-testbed.yaml")
case "${TESTBED_PROFILE:-}" in
  "")
    [[ -z "${TESTBED_HOST:-}" ]] || {
      echo "TESTBED_HOST='$TESTBED_HOST' needs TESTBED_PROFILE=m4 (host overlays exist for profile M4 only, D-058)" >&2
      exit 2
    } ;;
  m4)
    [[ -n "${TESTBED_HOST:-}" ]] || {
      echo "TESTBED_PROFILE=m4 needs TESTBED_HOST (mac-m5 or cs-epyc7763): host calibration lives in tracked files (D-058)" >&2
      exit 2
    }
    [[ "$TESTBED_HOST" =~ ^[a-z0-9][a-z0-9-]*$ && -f "$CHART/values-host-$TESTBED_HOST.yaml" ]] || {
      echo "TESTBED_HOST='$TESTBED_HOST' has no overlay $CHART/values-host-$TESTBED_HOST.yaml" >&2
      exit 2
    }
    VALUES_FILES+=("$CHART/values-testbed-m4.yaml" "$CHART/values-host-$TESTBED_HOST.yaml") ;;
  *) echo "TESTBED_PROFILE must be empty or m4, not '$TESTBED_PROFILE'" >&2; exit 2 ;;
esac
if [[ -n "${TESTBED_EXPERIMENT:-}" ]]; then
  [[ "$TESTBED_EXPERIMENT" =~ ^[a-z0-9][a-z0-9-]*$ && -f "$CHART/values-exp-$TESTBED_EXPERIMENT.yaml" ]] || {
    echo "TESTBED_EXPERIMENT='$TESTBED_EXPERIMENT' has no overlay $CHART/values-exp-$TESTBED_EXPERIMENT.yaml" >&2
    exit 2
  }
  VALUES_FILES+=("$CHART/values-exp-$TESTBED_EXPERIMENT.yaml")
fi
VALUES_ARGS=()
for f in "${VALUES_FILES[@]}"; do VALUES_ARGS+=(-f "$f"); done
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

if [[ "${TESTBED_RENDER:-}" == 1 ]]; then
  IMAGE=graybench/svc:render IMAGE_ID=render PICKER_IMAGE=graybench/picker:render PICKER_IMAGE_ID=render
  [[ -f "$REF_FILE" ]] && read -r IMAGE IMAGE_ID <"$REF_FILE"
  [[ -f "$PICKER_REF_FILE" ]] && read -r PICKER_IMAGE PICKER_IMAGE_ID <"$PICKER_REF_FILE"
  exec "$HELM" template graybench "$CHART" -n "$NS" "${VALUES_ARGS[@]}" \
    --set-file classesYaml="$ROOT/deploy/classes.yaml" \
    --set images.svc="$IMAGE" --set imageIDs.svc="$IMAGE_ID" \
    --set images.picker="$PICKER_IMAGE" --set imageIDs.picker="$PICKER_IMAGE_ID" \
    ${CAL_ARGS[@]+"${CAL_ARGS[@]}"}
fi

for t in "$KUBECTL" "$HELM" "$PY"; do
  [[ -x "$t" ]] || { echo "missing $t — run: make tools (and create .venv)" >&2; exit 1; }
done
for f in "$REF_FILE" "$PICKER_REF_FILE"; do
  [[ -f "$f" ]] || { echo "missing $f — run: make images" >&2; exit 1; }
done
k get --raw /readyz >/dev/null 2>&1 || { echo "cluster '$CTX' not reachable — run: make kind-up" >&2; exit 1; }
k get namespace "$NS" >/dev/null || { echo "namespace $NS missing — run: make kind-up" >&2; exit 1; }
read -r IMAGE IMAGE_ID <"$REF_FILE"
read -r PICKER_IMAGE PICKER_IMAGE_ID <"$PICKER_REF_FILE"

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

SET_ARGS=(--set-file classesYaml="$ROOT/deploy/classes.yaml"
  --set images.svc="$IMAGE" --set imageIDs.svc="$IMAGE_ID"
  --set images.picker="$PICKER_IMAGE" --set imageIDs.picker="$PICKER_IMAGE_ID"
  ${CAL_ARGS[@]+"${CAL_ARGS[@]}"})
GUARD="$ROOT/tools/it/release_guard.py"
GUARD_TMP="$(mktemp -d "${TMPDIR:-/tmp}/graybench-deploy.XXXXXX")"
trap 'rm -rf "$GUARD_TMP"' EXIT

# A deploy interrupted while helm waits (Ctrl-C) leaves the release pending: every later upgrade then fails with
# "another operation (install/upgrade/rollback) is in progress". A failed upgrade can also leave volumes in the live
# Deployments that the next upgrade does not remove (Helm 3 diffs against the last *deployed* revision); if their
# Secret is gone, new pods never start. Both are repaired here, with what was done printed (tools/it/release_guard.py).
echo "== release state (stuck helm lock, leftovers of a failed upgrade)"
"$HELM" list --kube-context "$CTX" -n "$NS" --all --filter '^graybench$' -o json >"$GUARD_TMP/releases.json"
helm_running=0
if pgrep -f 'helm .*(upgrade|install|rollback|uninstall).* graybench( |$)' >/dev/null 2>&1; then helm_running=1; fi
read -r lock_state lock_rev lock_status < <("$PY" -I "$GUARD" lock --releases "$GUARD_TMP/releases.json" \
  --release graybench --helm-running "$helm_running")
case "$lock_state" in
  ok)
    if [[ "$lock_rev" == - ]]; then echo "release graybench: not installed yet"
    else echo "release graybench: revision $lock_rev, $lock_status (no helm operation pending)"; fi ;;
  busy)
    echo "release graybench revision $lock_rev is $lock_status and a helm process is still working on it:" >&2
    pgrep -fl 'helm .*(upgrade|install|rollback|uninstall).* graybench( |$)' >&2 || true
    echo "wait for it to end (helm gives up after 6 min), then run this again" >&2
    exit 1 ;;
  stale)
    echo "release graybench revision $lock_rev was left $lock_status by an interrupted deploy (no helm process runs);"
    echo "removing that revision's record so this deploy can go on"
    k -n "$NS" delete secret "sh.helm.release.v1.graybench.v$lock_rev" ;;
  *) echo "release guard: unexpected answer '$lock_state'" >&2; exit 1 ;;
esac
"$HELM" template graybench "$CHART" -n "$NS" "${VALUES_ARGS[@]}" "${SET_ARGS[@]}" >"$GUARD_TMP/rendered.yaml"
k -n "$NS" get deployments -o json >"$GUARD_TMP/live-ns.json"
k -n graybench-system get deployments -o json >"$GUARD_TMP/live-picker.json"
"$PY" -I "$GUARD" drift --rendered "$GUARD_TMP/rendered.yaml" --live "$GUARD_TMP/live-ns.json" \
  --live "$GUARD_TMP/live-picker.json" --namespace "$NS" >"$GUARD_TMP/drift.tsv"
if [[ -s "$GUARD_TMP/drift.tsv" ]]; then
  while IFS=$'\t' read -r d_ns d_name d_vols d_patch; do
    echo "deployment $d_ns/$d_name has volumes the chart no longer renders ($d_vols): removing them and their mounts"
    k -n "$d_ns" patch deployment "$d_name" --type strategic -p "$d_patch"
  done <"$GUARD_TMP/drift.tsv"
else
  echo "no leftover volumes in the live Deployments"
fi

echo "== helm upgrade --install graybench (profile testbed${TESTBED_PROFILE:+ + $TESTBED_PROFILE}${TESTBED_HOST:+, host $TESTBED_HOST}${TESTBED_EXPERIMENT:+, experiment $TESTBED_EXPERIMENT}${TESTBED_CALIBRATION:+, calibration-only $TESTBED_CALIBRATION}, svc $IMAGE, picker $PICKER_IMAGE)"
"$HELM" upgrade --install graybench "$CHART" --kube-context "$CTX" -n "$NS" \
  "${VALUES_ARGS[@]}" "${SET_ARGS[@]}" \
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

echo "== deploy record (D-058 (c))"
revision="$("$HELM" status graybench --kube-context "$CTX" -n "$NS" -o json \
  | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["version"])')"
REC_ARGS=()
for f in "${VALUES_FILES[@]}"; do REC_ARGS+=(--values "$f"); done
for n in svc picker loadgen; do
  [[ -f "$ROOT/bin/image/$n.ref" ]] && REC_ARGS+=(--image "$n=$ROOT/bin/image/$n.ref")
done
python3 -I "$ROOT/tools/it/deploy_record.py" --root "$ROOT" --profile "${TESTBED_PROFILE:-}" \
  --host "${TESTBED_HOST:-}" --calibration "${TESTBED_CALIBRATION:-}" --experiment "${TESTBED_EXPERIMENT:-}" \
  "${REC_ARGS[@]}" \
  --set-file "$ROOT/deploy/classes.yaml" --helm-revision "$revision"

echo "deploy-testbed: done"
