#!/usr/bin/env bash
# IT config_dump (AT-I07, P-M5.1): with the arm c3cg_pergw applied, the Envoy config dump of BOTH replicas shows, for
# each of the four class routes, an ext_proc filter with failure_mode_allow true, message_timeout 10 ms and
# request-headers-only processing (EG defaults would be fail-closed, 200 ms, nothing sent), enabled only on that route,
# and the route's cluster uses override_host (header x-gateway-destination-endpoint) with a LeastRequest fallback.
# Development host: functional evidence only (PROXY + K8S-dev, D-042). Raw dumps stay under .graybench-data (ignored).
set -euo pipefail
NAME=config_dump
# shellcheck source=tools/it/picker_it_lib.sh
source "$(dirname "$0")/picker_it_lib.sh"
trap on_exit EXIT

RUN_ID="it-config-dump-$(date -u +%Y%m%dt%H%M%Sz)"
OUT="$DATA_DIR/it/$NAME/$RUN_ID"
preflight
mkdir -p "$OUT"
echo "run $RUN_ID: arm $ARM; output $OUT"
apply_arm
dumps=()
while read -r pod ip; do
  envoy_admin "$pod" "/config_dump" "$OUT/$pod.json"
  echo "config dump: $pod ($ip) $(wc -c <"$OUT/$pod.json" | tr -d ' ') bytes"
  dumps+=("$OUT/$pod.json")
done < <(envoy_pods)

if "$PY" -I "$REPORT" config-dump "${dumps[@]}" | tee "$OUT/report.txt"; then
  fails=0
else
  fails="$(grep -c ': FAIL' "$OUT/report.txt" || true)"
fi
checks="$(grep -c '^check ' "$OUT/report.txt" || true)"
if [[ "$fails" == 0 ]]; then
  finish PASS "$checks/$checks checks on ${#dumps[@]} Envoy replicas (failure_mode_allow true, message_timeout 0.010s, request headers only, override_host + least_request fallback)"
else
  finish FAIL "$fails of $checks checks failed (see $OUT/report.txt)"
fi
