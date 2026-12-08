#!/usr/bin/env bash
# IT svc_healthy (P-M1.3; tracker M1.3, ai-workflow P06). Runs the loadgen Job in kind with the classes.yaml mix
# through the Gateway (both Envoy pods, shares 0.5 / 0.5) against the healthy testbed (`make deploy-testbed`) and
# checks:
#   svc_pods  5 svc pods Ready (2/2: svc + Toxiproxy sidecar), spread over both workers, QoS Guaranteed, running the
#             image of bin/image/svc.ref; depstub and postgres Ready
#   job       the loadgen Job completes (exit 0)
#   rate      every arrival sent, none dropped; measured-window achieved rate within 2 % of the seed's scheduled
#             rate for that window (the Poisson count; the deviation from the nominal rate is printed)
#   slo       every class's p99 (client side, 2xx, measured window) within its classes.yaml SLO
#   non2xx    0 non-2xx responses and 0 failed requests
#   pod_echo  100 % of responses carry x-graybench-pod, each a current svc pod UID; all 5 pods served
# and prints the per-class p50/p99 table (and mean vs the calibration target), per-pod CPU use and throttling, and the
# predicted svc CPU use at 300 req/s (tools/it/svc_healthy_report.py).
#
# Rate: 80 req/s total (decision D-036 "M1.3 IT rate deviation", user 2026-12-04): the library's 300 req/s and the
# rule "300 if the predicted svc CPU use ≤ 60 %, else the highest rate giving ≤ 50 %" (≈ 107–117 req/s here) are
# not SLO-feasible on the 8-CPU Docker VM (CFS throttling of Postgres and the svc pods); the calibration (D-035) is
# done at 80 req/s. Measured ceiling and evidence: deploy/TESTBED.md §8.
#
# Environment overrides (calibration runs, deploy/TESTBED.md §8):
#   SVC_IT_MODE=calibration  output under .graybench-data/calibration/svc/ instead of .graybench-data/it/svc_healthy/
#   SVC_IT_SEED, SVC_IT_RATE, SVC_IT_DURATION_S, SVC_IT_WARMUP_S
#   SVC_IT_OUT_SUBDIR=<dir>  output under .graybench-data/<dir>/<run_id> (P-M1.7 stability series; the loadgen scenario
#                            and so the schedule stay those of the mode)
#   SVC_IT_SAMPLER=on|off    stall sampler (default on; off only for overhead/observer-effect measurements)
#
# P-M1.7 additions (report-only; the six pass criteria above are unchanged):
#   - quiet-machine guard (macOS): the run is wrapped in `caffeinate -dims`; `pmset -g batt` must report AC power, else
#     "FAIL not on charger"; the macOS load average before the run is printed and stored (quiet_machine.json);
#   - a background sampler (tools/it/stall_sampler.py, explicit timeouts, stopped in the EXIT trap) writes
#     sampler/ (v2 since P-M1.7b: one long-lived reader per kind node, one psql \watch session, host load
#     in-process; no host process spawned per second; v1 wrote samples.jsonl); after the report, tools/it/stall_timeline.py writes timeline.json (1 s bins: sent, completed,
#     p50/p99 per class, non-2xx; PSI, pod CPU and throttling, host load, Postgres checkpoints/activity) and prints
#     the per-bin and stall-episode summary (with the sampler off: client-side bins and episodes only). Neither
#     affects PASS/FAIL.
# P-OPS1a addition (Linux hosts, D-054; report-only): the quiet-machine record without a gate — /proc/loadavg and the
#   steal share of all CPU time over 5 s (/proc/stat) before the run, printed and stored in quiet_machine.json
#   (linux_loadavg_before, linux_steal_pct_before).
# Run data stays in .graybench-data (git-ignored, never committed); the Job and its ConfigMap are deleted at the end.
set -euo pipefail

# Quiet-machine guard (P-M1.7): keep the Mac awake for the whole run (display, idle, disk and system sleep).
if [[ "$(uname -s)" == Darwin && -z "${GRAYBENCH_CAFFEINATED:-}" ]]; then
  exec env GRAYBENCH_CAFFEINATED=1 caffeinate -dims "$0" "$@"
fi

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
KUBECTL="$ROOT/.tools/bin/kubectl"
CTX=kind-graybench
NS=graybench
EG_NS=envoy-gateway-system
DATA_DIR="$ROOT/.graybench-data"
LOADGEN_REF="$ROOT/bin/image/loadgen.ref"
SVC_REF="$ROOT/bin/image/svc.ref"
TEMPLATE="$ROOT/deploy/testbed/templates/loadgen-job.yaml"
REPORT="$ROOT/tools/it/svc_healthy_report.py"
ENVOY_SELECTOR=gateway.envoyproxy.io/owning-gateway-name=graybench,gateway.envoyproxy.io/owning-gateway-namespace=graybench
MODE="${SVC_IT_MODE:-it}"
# IT seed 69011 from the unit-test block 69000–69099 (as the loadgen IT's 69010); calibration seeds 91100–91199
# (experiments/SEED_REGISTRY.md).
SEED="${SVC_IT_SEED:-69011}"
# IT rate: D-036 (deploy/TESTBED.md §8).
RATE_PER_S="${SVC_IT_RATE:-80}"
DURATION_S="${SVC_IT_DURATION_S:-60}"
WARMUP_S="${SVC_IT_WARMUP_S:-0}"
TOLERANCE=0.02
NAME=svc_healthy
SAMPLER="${SVC_IT_SAMPLER:-on}"
[[ "$SAMPLER" == on || "$SAMPLER" == off ]] || { echo "SVC_IT_SAMPLER must be on or off"; exit 2; }
[[ "$MODE" == it || "$MODE" == calibration ]] || { echo "SVC_IT_MODE must be it or calibration"; exit 2; }

k() { "$KUBECTL" --context "$CTX" "$@"; }

[[ -x "$KUBECTL" ]] || { echo "IT $NAME: FAIL kubectl missing (make tools)"; exit 1; }
[[ -d "$DATA_DIR" ]] || { echo "IT $NAME: FAIL no run-data folder (make kind-up)"; exit 1; }
[[ -f "$LOADGEN_REF" && -f "$SVC_REF" ]] || { echo "IT $NAME: FAIL image refs missing (make deploy-testbed)"; exit 1; }
k get --raw /readyz >/dev/null 2>&1 || { echo "IT $NAME: FAIL cluster '$CTX' not reachable (make kind-up)"; exit 1; }
read -r IMAGE _ <"$LOADGEN_REF"
read -r SVC_IMAGE _ <"$SVC_REF"
QUIET_BATT=""
QUIET_LOAD=""
if [[ "$(uname -s)" == Darwin ]]; then
  QUIET_BATT="$(pmset -g batt | head -1)"
  [[ "$QUIET_BATT" == *"AC Power"* ]] || { echo "IT $NAME: FAIL not on charger ($QUIET_BATT)"; exit 1; }
  QUIET_LOAD="$(sysctl -n vm.loadavg)"
  echo "quiet-machine guard: caffeinate -dims; $QUIET_BATT; macOS load average $QUIET_LOAD"
fi
QUIET_STEAL=""
if [[ "$(uname -s)" == Linux ]]; then
  # Record only (D-054): nothing here can stop a run.
  read -r _ a1 a2 a3 a4 a5 a6 a7 a8 _ </proc/stat
  sleep 5
  read -r _ b1 b2 b3 b4 b5 b6 b7 b8 _ </proc/stat
  QUIET_LOAD="$(cut -d' ' -f1-3 /proc/loadavg)"
  total=$(((b1 + b2 + b3 + b4 + b5 + b6 + b7 + b8) - (a1 + a2 + a3 + a4 + a5 + a6 + a7 + a8)))
  QUIET_STEAL="$(awk -v s=$((b8 - a8)) -v t="$total" 'BEGIN { if (t > 0) printf "%.3f", 100 * s / t }')"
  echo "quiet-machine record (Linux, no gate): load average $QUIET_LOAD; steal ${QUIET_STEAL:-?} % of CPU time over 5 s"
fi

FAILED=()
TOTAL=0
report() { # report <name> <PASS|FAIL> <detail>
  TOTAL=$((TOTAL + 1))
  echo "check $1: $2 $3"
  [[ "$2" == PASS ]] || FAILED+=("$1")
}
finish() {
  if [[ ${#FAILED[@]} -eq 0 ]]; then
    echo "IT $NAME ($MODE): PASS $TOTAL/$TOTAL checks"
    exit 0
  fi
  echo "IT $NAME ($MODE): FAIL ${#FAILED[@]}/$TOTAL checks failed: ${FAILED[*]}"
  exit 1
}

STAMP="$(date -u +%Y%m%dt%H%M%Sz)"
if [[ "$MODE" == calibration ]]; then
  RUN_ID="cal-svc-$SEED-$STAMP"
  REL_OUT="calibration/svc/$RUN_ID"
else
  RUN_ID="it-svc-healthy-$STAMP"
  REL_OUT="it/$NAME/$RUN_ID"
fi
[[ -n "${SVC_IT_OUT_SUBDIR:-}" ]] && REL_OUT="$SVC_IT_OUT_SUBDIR/$RUN_ID"
JOB="loadgen-$RUN_ID"
HOST_OUT="$DATA_DIR/$REL_OUT"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/graybench-it.XXXXXX")"
SAMPLER_PID=""
stop_sampler() {
  [[ -n "$SAMPLER_PID" ]] || return 0
  kill -TERM "$SAMPLER_PID" 2>/dev/null || true
  # v2 stops its node readers, reads their logs and ends its psql session: allow 30 s.
  for _ in $(seq 1 300); do kill -0 "$SAMPLER_PID" 2>/dev/null || break; sleep 0.1; done
  kill -KILL "$SAMPLER_PID" 2>/dev/null || true
  wait "$SAMPLER_PID" 2>/dev/null || true
  SAMPLER_PID=""
}
cleanup() {
  stop_sampler
  k -n "$NS" delete job "$JOB" --ignore-not-found --cascade=foreground --wait=true --timeout=120s >/dev/null 2>&1 || true
  k -n "$NS" delete configmap "$JOB" --ignore-not-found >/dev/null 2>&1 || true
  rm -rf "$TMP"
}
trap cleanup EXIT

# --- svc_pods -----------------------------------------------------------------------------------------------------
k -n "$NS" get pods -o json >"$TMP/tb_pods.json"
k get nodes -o json >"$TMP/nodes.json"
svc_out="$(python3 -I - "$TMP/tb_pods.json" "$TMP/nodes.json" "$SVC_IMAGE" "$TMP/svc_pods.json" 2>&1 <<'PY'
import json, sys
pods, nodes = (json.load(open(a, encoding="utf-8")) for a in sys.argv[1:3])
image, out = sys.argv[3], sys.argv[4]
workers = {n["metadata"]["name"] for n in nodes["items"]
           if "node-role.kubernetes.io/control-plane" not in n["metadata"].get("labels", {})}
def ready(p):
    return any(c["type"] == "Ready" and c["status"] == "True" for c in p.get("status", {}).get("conditions", []))
live = [p for p in pods["items"] if not p["metadata"].get("deletionTimestamp")]
def app(p):
    return p["metadata"].get("labels", {}).get("app.kubernetes.io/name")
svc = sorted((p for p in live if app(p) == "svc"), key=lambda p: p["metadata"]["name"])
errs = []
if len(svc) != 5 or not all(ready(p) for p in svc):
    errs.append(f"{len(svc)} svc pods, ready {[ready(p) for p in svc]}")
if {p["spec"].get("nodeName") for p in svc} != workers:
    errs.append(f"svc nodes {sorted({p['spec'].get('nodeName') for p in svc})} != workers {sorted(workers)}")
for p in svc:
    if p["status"].get("qosClass") != "Guaranteed":
        errs.append(f"{p['metadata']['name']} QoS {p['status'].get('qosClass')}")
    imgs = {c["name"]: c["image"] for c in p["spec"]["containers"]}
    if imgs.get("svc") != image:
        errs.append(f"{p['metadata']['name']} image {imgs.get('svc')} != {image}")
    st = {c["name"]: c.get("ready") for c in (p["status"].get("containerStatuses") or [])
          + (p["status"].get("initContainerStatuses") or [])}
    if not (st.get("svc") and st.get("toxiproxy")):
        errs.append(f"{p['metadata']['name']} containers ready {st}")
for name in ("depstub", "postgres"):
    if not any(app(p) == name and ready(p) for p in live):
        errs.append(f"{name} not Ready")
json.dump([{"uid": p["metadata"]["uid"], "name": p["metadata"]["name"], "node": p["spec"]["nodeName"]} for p in svc],
          open(out, "w", encoding="utf-8"))
per_node = {}
for p in svc:
    per_node[p["spec"]["nodeName"]] = per_node.get(p["spec"]["nodeName"], 0) + 1
print(("FAIL\t" + "; ".join(errs)) if errs else
      f"PASS\t5 svc pods Ready 2/2 (svc + toxiproxy), QoS Guaranteed, image {image}, per node {per_node}; depstub and postgres Ready")
PY
)" || svc_out="FAIL	pod check script failed: ${svc_out//$'\n'/ }"
IFS=$'\t' read -r st detail <<<"$svc_out"
report svc_pods "$st" "$detail"
[[ "$st" == PASS ]] || finish

# --- targets --------------------------------------------------------------------------------------------------------
k -n "$EG_NS" get pods -l "$ENVOY_SELECTOR" -o json >"$TMP/pods.json"
k -n "$EG_NS" get services -l "$ENVOY_SELECTOR" -o json >"$TMP/svc.json"
python3 -I - "$TMP/pods.json" "$TMP/svc.json" "$TMP/targets.json" <<'PY'
import json, sys
pods, svcs = (json.load(open(a, encoding="utf-8")) for a in sys.argv[1:3])
def ready(p):
    return any(c["type"] == "Ready" and c["status"] == "True" for c in p.get("status", {}).get("conditions", []))
live = sorted((p for p in pods["items"] if not p["metadata"].get("deletionTimestamp") and ready(p)),
              key=lambda p: p["metadata"]["name"])
ports = [pt for s in svcs["items"] for pt in s["spec"]["ports"] if pt["port"] == 80]
if len(live) != 2 or len(ports) != 1 or not isinstance(ports[0].get("targetPort"), int):
    sys.exit(f"{len(live)} Ready Envoy pods, port-80 entries {ports}")
port = ports[0]["targetPort"]
json.dump([{"gateway_id": f"envoy-{i}", "addr": f"{p['status']['podIP']}:{port}", "share": 0.5}
           for i, p in enumerate(live)], open(sys.argv[3], "w", encoding="utf-8"))
PY

# --- job ------------------------------------------------------------------------------------------------------------
python3 -I - "$TMP/targets.json" "$TMP/spec.json" "$RUN_ID" "$SEED" "$RATE_PER_S" "$DURATION_S" "$WARMUP_S" \
  "/graybench-data/$REL_OUT" "$MODE" <<'PY'
import json, sys
targets_path, out, run_id, seed, rate, duration, warmup, out_dir, mode = sys.argv[1:10]
spec = {
    "run_id": run_id, "scenario": f"svc-healthy-{mode}", "seed": int(seed),
    "classes_path": "/etc/graybench/run/classes.yaml",
    "phases": [{"start_s": 0, "rate_per_s": float(rate)}], "duration_s": float(duration), "warmup_s": float(warmup),
    "targets": json.load(open(targets_path, encoding="utf-8")),
    "host_header": "graybench.test", "max_inflight": 4096, "out_dir": out_dir,
}
json.dump(spec, open(out, "w", encoding="utf-8"), indent=2)
PY
k -n "$NS" create configmap "$JOB" --from-file=spec.json="$TMP/spec.json" \
  --from-file=classes.yaml="$ROOT/deploy/classes.yaml" >/dev/null
k -n "$NS" label configmap "$JOB" app.kubernetes.io/name=loadgen app.kubernetes.io/part-of=graybench \
  graybench.io/run-id="$RUN_ID" >/dev/null
sed -e "s|__JOB_NAME__|$JOB|g" -e "s|__RUN_ID__|$RUN_ID|g" -e "s|__LOADGEN_CPU__|250m|g" -e "s|__IMAGE__|$IMAGE|g" \
  -e "s|__DEADLINE_S__|$((${DURATION_S%.*} + 5 + 120))|g" "$TEMPLATE" >"$TMP/job.yaml"
grep -v '^ *#' "$TMP/job.yaml" | grep -q '__[A-Z_]*__' && { echo "IT $NAME: FAIL unfilled placeholder in the Job"; exit 1; }
echo "run $RUN_ID ($MODE): loadgen $IMAGE, svc $SVC_IMAGE, seed $SEED, $RATE_PER_S req/s for $DURATION_S s" \
  "(warm-up $WARMUP_S s), out $HOST_OUT"
k get pods -A -o json >"$TMP/all_pods.json"
python3 -I "$REPORT" cpu-snapshot "$TMP/all_pods.json" "$TMP/cpu_before.json"
mkdir -p "$HOST_OUT"
python3 -I - "$HOST_OUT/quiet_machine.json" "$QUIET_BATT" "$QUIET_LOAD" "$SAMPLER" "${GRAYBENCH_CAFFEINATED:-}" \
  "$(uname -s)" "$QUIET_STEAL" <<'PY'
import json, sys
out, batt, load, sampler, caf, system, steal = sys.argv[1:8]
if system == "Linux":
    rec = {"linux_loadavg_before": load, "linux_steal_pct_before": float(steal) if steal else None,
           "sampler": sampler}
else:
    rec = {"pmset_batt": batt, "macos_loadavg_before": load, "sampler": sampler,
           "caffeinate": "caffeinate -dims" if caf else ""}
json.dump(rec, open(out, "w", encoding="utf-8"), indent=1)
PY
if [[ "$SAMPLER" == on ]]; then
  NODES="$(k get nodes -o jsonpath='{range .items[*]}{.metadata.name}{","}{end}')"
  python3 -I "$ROOT/tools/it/stall_sampler.py" --out-dir "$HOST_OUT/sampler" --kubectl "$KUBECTL" \
    --context "$CTX" --nodes "$NODES" &
  SAMPLER_PID=$!
  sleep 3
fi
k apply -f "$TMP/job.yaml" >/dev/null
job_state=""
for _ in $(seq 1 $((${DURATION_S%.*} + 180))); do
  job_state="$(k -n "$NS" get job "$JOB" -o jsonpath='{range .status.conditions[?(@.status=="True")]}{.type}{" "}{end}' 2>/dev/null || true)"
  [[ "$job_state" == *Complete* || "$job_state" == *Failed* ]] && break
  sleep 1
done
python3 -I "$REPORT" cpu-snapshot "$TMP/all_pods.json" "$TMP/cpu_after.json"
pod="$(k -n "$NS" get pods -l job-name="$JOB" -o jsonpath='{.items[0].metadata.name}')"
echo "--- loadgen log ($pod) ---"
k -n "$NS" logs --timestamps "$pod" >"$TMP/loadgen.log" 2>&1 || true
cut -c1-400 "$TMP/loadgen.log" | sed 's/^/  /'
echo "---"
k get pods -A -o json >"$TMP/all_pods_after.json" 2>/dev/null || cp "$TMP/all_pods.json" "$TMP/all_pods_after.json"
if [[ "$SAMPLER" == on ]]; then sleep 2; stop_sampler; fi
if [[ "$job_state" == *Complete* ]]; then
  report job PASS "Complete on $(k -n "$NS" get pod "$pod" -o jsonpath='{.spec.nodeName}')"
else
  report job FAIL "conditions '$job_state'"
  finish
fi

# --- rate -------------------------------------------------------------------------------------------------------------
rate_out="$(python3 -I - "$HOST_OUT" "$RATE_PER_S" "$TOLERANCE" 2>&1 <<'PY'
import json, sys
out, rate, tol = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
s = json.load(open(f"{out}/loadgen_summary.json", encoding="utf-8"))
m = s["measured_window"]
# The Poisson count of the seed differs from rate × window (sd ≈ 1/sqrt(n): 1.6 % at 60 req/s × 60 s), so the sender is
# judged against the scheduled count of the window; the deviation from the nominal rate is printed.
sched_rate = m["scheduled"] / (m["end_s"] - m["start_s"])
dev = (m["achieved_rate_per_s"] - sched_rate) / sched_rate
nominal = (m["achieved_rate_per_s"] - rate) / rate
ok = abs(dev) <= tol and s["dropped_client_overload"] == 0 and s["complete"] and s["sent"] == s["scheduled"]
print(f"{'PASS' if ok else 'FAIL'}\tachieved {m['achieved_rate_per_s']:.2f} req/s over [{m['start_s']:g}, {m['end_s']:g}) s "
      f"({dev:+.3%} vs the scheduled {sched_rate:.2f}; {nominal:+.3%} vs nominal {rate:g}); scheduled {s['scheduled']}, "
      f"sent {s['sent']}, dropped {s['dropped_client_overload']}; "
      f"send lag p99 {s['send_lag_p99_us']} us; schedule_hash {s['schedule_hash'][:12]}; classes_hash {s['classes_hash'][:12]}")
PY
)" || rate_out="FAIL	summary script failed: ${rate_out//$'\n'/ }"
IFS=$'\t' read -r st detail <<<"$rate_out"
report rate "$st" "$detail"

# --- report: slo, non2xx, pod_echo ------------------------------------------------------------------------------------
rep_out="$(python3 -I "$REPORT" report "$HOST_OUT" "$TMP/cpu_before.json" "$TMP/cpu_after.json" \
  "$ROOT/deploy/classes.yaml" "$RATE_PER_S" "$TMP/svc_pods.json" "$TMP/targets.json" "$HOST_OUT/svc_report.json" 2>&1)" \
  || rep_out="slo	FAIL	report script failed: ${rep_out//$'\n'/ }"
while IFS=$'\t' read -r name status detail; do
  if [[ "$name" == "#" ]]; then echo "  $status"; elif [[ -n "$name" ]]; then report "$name" "$status" "$detail"; fi
done <<<"$rep_out"
echo "report: $HOST_OUT/svc_report.json"

# --- stall timeline (report-only, P-M1.7) ----------------------------------------------------------------------------
cp "$TMP/loadgen.log" "$HOST_OUT/loadgen.log"
cp "$TMP/all_pods.json" "$HOST_OUT/pods_before.json"
cp "$TMP/all_pods_after.json" "$HOST_OUT/pods_after.json"
if [[ -f "$HOST_OUT/requests.jsonl.gz" ]]; then
  samples="-"   # sampler off: client-side bins and episodes only
  [[ "$SAMPLER" == on && -s "$HOST_OUT/sampler/meta.json" ]] && samples="$HOST_OUT/sampler"
  if ! tl_out="$(python3 -I "$ROOT/tools/it/stall_timeline.py" "$HOST_OUT" "$samples" \
      "$HOST_OUT/loadgen.log" "$HOST_OUT/pods_before.json" "$HOST_OUT/pods_after.json" 2>&1)"; then
    tl_out="#	stall timeline failed (report-only): ${tl_out//$'\n'/ }"
  fi
  while IFS=$'\t' read -r _ text; do echo "  $text"; done <<<"$tl_out"
fi

finish
