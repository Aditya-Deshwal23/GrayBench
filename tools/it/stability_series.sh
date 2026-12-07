#!/usr/bin/env bash
# P-M1.7 testbed stability series: back-to-back, unchanged `svc_healthy` runs (80 req/s × 60 s unless SVC_IT_RATE is
# set), one per seed. Testbed stability data — not B0, not A/A.
#
#   tools/it/stability_series.sh <series-name> <first-seed> <last-seed> [<arms>]
#
# <arms> (P-M1.7b): comma-separated stall-sampler settings used in turn, one per seed (e.g. "off,on" = OFF, LIGHT,
# OFF, LIGHT …); default "on". STABILITY_BASE sets the data folder below .graybench-data (default stability/p-m1.7).
# STABILITY_COOLDOWN_S (P-M1.7c, D-053): idle seconds after every run but the last (default 0 = back to back, as before);
# the IT's own SVC_IT_RATE / SVC_IT_DURATION_S / SVC_IT_WARMUP_S pass through the environment.
#
# Before every run: asserts `select count(*) from items` = 200 000 (a Postgres restart without the migration empties
# the table; deploy/TESTBED.md §8.8) and stops the series otherwise. If the IT's quiet-machine guard trips ("FAIL not
# on charger"; no run is started then), the series waits 60 s and retries the same seed (logged in series.log as
# "guard tripped"); a seed is never skipped. Each run's output goes to .graybench-data/<base>/<series-name>/<run_id>;
# the IT's console output and exit code go to <series-name>/series.log and series.tsv (seed, rc, result, run_dir,
# arm). Ends with tools/it/stall_series_report.py over the series. Seeds: experiments/SEED_REGISTRY.md.
set -uo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
KUBECTL="$ROOT/.tools/bin/kubectl"
SERIES="${1:?series name}"
FIRST="${2:?first seed}"
LAST="${3:?last seed}"
IFS=, read -r -a ARMS <<<"${4:-on}"
for a in "${ARMS[@]}"; do [[ "$a" == on || "$a" == off ]] || { echo "arm must be on or off: $a"; exit 2; }; done
SUB="${STABILITY_BASE:-stability/p-m1.7}/$SERIES"
COOLDOWN_S="${STABILITY_COOLDOWN_S:-0}"
[[ "$COOLDOWN_S" =~ ^[0-9]+$ ]] || { echo "STABILITY_COOLDOWN_S must be a whole number of seconds: $COOLDOWN_S"; exit 2; }
DIR="$ROOT/.graybench-data/$SUB"
mkdir -p "$DIR"
LOG="$DIR/series.log"
TSV="$DIR/series.tsv"
[[ -f "$TSV" ]] || printf 'seed\trc\tresult\trun_dir\tarm\n' >"$TSV"

items() {
  "$KUBECTL" --context kind-graybench -n graybench exec deploy/postgres -c postgres -- \
    psql -U graybench -d graybench -Atc 'select count(*) from items' 2>&1
}

i=0
for seed in $(seq "$FIRST" "$LAST"); do
  arm="${ARMS[$((i % ${#ARMS[@]}))]}"
  i=$((i + 1))
  while :; do
    n="$(items)"
    if [[ "$n" != 200000 ]]; then
      echo "series $SERIES: STOP before seed $seed: items = '$n' (expected 200000; run make deploy-testbed)" | tee -a "$LOG"
      exit 1
    fi
    echo "=== seed $seed arm $arm ($(date -u +%FT%TZ)); items $n ===" | tee -a "$LOG"
    out="$(SVC_IT_SEED="$seed" SVC_IT_SAMPLER="$arm" SVC_IT_OUT_SUBDIR="$SUB" "$ROOT/tools/it/test_svc_healthy.sh" 2>&1)"
    rc=$?
    printf '%s\n' "$out" >>"$LOG"
    if printf '%s\n' "$out" | grep -q 'FAIL not on charger'; then
      echo "series $SERIES: guard tripped before seed $seed ($(date -u +%FT%TZ)); waiting 60 s, then retrying the same seed" \
        | tee -a "$LOG"
      sleep 60
      continue
    fi
    break
  done
  run_dir="$(printf '%s\n' "$out" | sed -n 's/^report: \(.*\)\/svc_report.json$/\1/p' | tail -1)"
  result="$(printf '%s\n' "$out" | grep -E '^IT svc_healthy' | tail -1)"
  printf '%s\t%s\t%s\t%s\t%s\n' "$seed" "$rc" "$result" "$run_dir" "$arm" >>"$TSV"
  printf '%s\n' "$out" | grep -E '^check |^IT svc_healthy|stall timeline|  episode|sampler graybench' | sed "s/^/  [$seed $arm] /"
  if [[ "$COOLDOWN_S" -gt 0 && "$seed" -lt "$LAST" ]]; then
    echo "cool-down ${COOLDOWN_S} s after seed $seed ($(date -u +%FT%TZ))" | tee -a "$LOG"
    sleep "$COOLDOWN_S"
  fi
done
python3 -I "$ROOT/tools/it/stall_series_report.py" "$DIR"
