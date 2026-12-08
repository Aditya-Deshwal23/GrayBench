#!/usr/bin/env bash
# Gate B0 pilot (P-M2.3b; D-063, editor rule D-062) — "pilot, not B0": never part of B0.
#
#   tools/it/b0_pilot.sh <host-sampler.jsonl>
#
# Nine healthy runs of tools/it/test_svc_healthy.sh (mode it, sampler on, 60 s warm-up + 180 s measured) on the B0
# deployment (TESTBED_PROFILE=m4 TESTBED_HOST=cs-epyc7763 TESTBED_EXPERIMENT=b0), seeds 90900–90908 at the interleaved
# rates 55, 60, 65, 55, 60, 65, 55, 60, 65 req/s, 30 s idle between runs. Started once as ONE detached job.
# Right after each run the job reads the run's editor verdict (tools/it/qualification_report.py editor-run against the
# host sampler file): "noise-void" ⇒ the run is kept and listed, and repeated at once with the same seed and rate;
# STOP if the repeat is also noise-void, if the session's noise-void count reaches max(3, 10 % of 9) = 3, or if a run
# window has no editor records ("no data": the cap cannot be checked). Before every run: `select count(*) from items`
# = 200 000, else STOP (as tools/it/stability_series.sh).
# Output: .graybench-data/b0-realism/pilot/ — one directory per run, series.tsv (seed, rc, result, run_dir, arm,
# rate, attempt, editor), pilot.log. R_B0 is then derived by `qualification_report.py pilot` (D-063 rule).
# Seeds: experiments/SEED_REGISTRY.md (90900–90909, pilot). PILOT_SEEDS, PILOT_RATES, PILOT_IDLE_S, PILOT_DIR,
# PILOT_IT, PILOT_EDITOR and PILOT_ITEMS override the declared plan and tools for the unit tests of this script only
# (tools/it/tests/test_b0_pilot.py).
set -uo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
KUBECTL="$ROOT/.tools/bin/kubectl"
HOST_JSONL="${1:?host sampler file}"
read -r -a SEEDS <<<"${PILOT_SEEDS:-90900 90901 90902 90903 90904 90905 90906 90907 90908}"
read -r -a RATES <<<"${PILOT_RATES:-55 60 65 55 60 65 55 60 65}"
IDLE_S="${PILOT_IDLE_S:-30}"
MAX_VOID=3 # max(3, 10 % of 9 planned runs), D-062
SUB="b0-realism/pilot"
DIR="${PILOT_DIR:-$ROOT/.graybench-data/$SUB}"
IT="${PILOT_IT:-$ROOT/tools/it/test_svc_healthy.sh}"
REPORT="$ROOT/tools/it/qualification_report.py"
[[ ${#SEEDS[@]} -eq ${#RATES[@]} ]] || { echo "seeds and rates differ in length"; exit 2; }
mkdir -p "$DIR"
LOG="$DIR/pilot.log"
TSV="$DIR/series.tsv"
[[ -f "$TSV" ]] || printf 'seed\trc\tresult\trun_dir\tarm\trate\tattempt\teditor\n' >"$TSV"

say() { echo "$*" | tee -a "$LOG"; }
stop() { say "PILOT STOPPED $(date -u +%FT%TZ): $*"; exit 1; }
items() {
  if [[ -n "${PILOT_ITEMS:-}" ]]; then echo "$PILOT_ITEMS"; return; fi
  "$KUBECTL" --context kind-graybench -n graybench exec deploy/postgres -c postgres -- \
    psql -U graybench -d graybench -Atc 'select count(*) from items' 2>&1
}

say "PILOT (pilot, not B0) started $(date -u +%FT%TZ): seeds ${SEEDS[*]}; rates ${RATES[*]}; idle ${IDLE_S} s"
voids=0
first=1
for i in "${!SEEDS[@]}"; do
  seed="${SEEDS[$i]}"
  rate="${RATES[$i]}"
  attempt=1
  while :; do
    if [[ $first -eq 0 ]]; then
      sleep "$IDLE_S"
    fi
    first=0
    n="$(items)"
    [[ "$n" == 200000 ]] || stop "items = '$n' before seed $seed (expected 200000)"
    say "=== seed $seed rate $rate attempt $attempt ($(date -u +%FT%TZ)) ==="
    out="$(SVC_IT_SEED="$seed" SVC_IT_RATE="$rate" SVC_IT_DURATION_S=240 SVC_IT_WARMUP_S=60 SVC_IT_SAMPLER=on \
      SVC_IT_OUT_SUBDIR="$SUB" "$IT" 2>&1)"
    rc=$?
    printf '%s\n' "$out" >>"$LOG"
    run_dir="$(printf '%s\n' "$out" | sed -n 's/^report: \(.*\)\/svc_report.json$/\1/p' | tail -1)"
    result="$(printf '%s\n' "$out" | grep -E '^IT svc_healthy' | tail -1)"
    verdict="no data"
    if [[ -n "$run_dir" ]]; then
      if [[ -n "${PILOT_EDITOR:-}" ]]; then
        ed="$("$PILOT_EDITOR" "$run_dir" "$HOST_JSONL" 2>&1)"
      else
        ed="$(python3 -I "$REPORT" editor-run "$run_dir" "$HOST_JSONL" 2>&1)"
      fi
      case $? in
        0) verdict="within cap" ;;
        3) verdict="noise-void" ;;
        *) verdict="no data" ;;
      esac
      say "  [$seed] $result; $ed"
    else
      say "  [$seed] $result; no run directory"
    fi
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$seed" "$rc" "$result" "$run_dir" baseline "$rate" "$attempt" \
      "$verdict" >>"$TSV"
    [[ "$verdict" == "no data" ]] && stop "seed $seed: no editor data for the run window (cap cannot be checked)"
    if [[ "$verdict" == noise-void ]]; then
      voids=$((voids + 1))
      say "  [$seed] NOISE-VOID (count $voids of $MAX_VOID allowed before STOP)"
      [[ $voids -ge $MAX_VOID ]] && stop "noise-void count reached $MAX_VOID"
      [[ $attempt -ge 2 ]] && stop "seed $seed: the repeat is also noise-void"
      attempt=$((attempt + 1))
      continue
    fi
    break
  done
done
say "PILOT FINISHED $(date -u +%FT%TZ); noise-void runs: $voids"
