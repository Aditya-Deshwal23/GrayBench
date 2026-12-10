// SYNTHETIC API responses for the console testbed run (tests only; never imported by src/). They
// follow the API models exactly (typed against the generated schema) and the profile values the
// server fixes (console/api/demo.py: seed 69011, 50 req/s, 60 s, no fault). No real console run had
// happened when these tests were written; the API side of the same states is tested in
// console/api/tests/test_demo.py on a synthetic tree.
import type { Schemas } from "../src/api/client";

type Preflight = Schemas["DemoPreflight"];
type Run = Schemas["DemoRun"];
type RunView = Schemas["DemoRunView"];
type RunList = Schemas["DemoRunList"];

const at = (value: string) => ({ value, clock: "api_host_wall" as const });
const NOW = at("2026-12-10T12:00:00.000000Z");
const LABEL = "Testbed run — development machine, functional check, not a measurement";
const EVIDENCE = {
  level: "K8S-dev" as const,
  label: "Real testbed · dev host",
  tooltip: "Real testbed — development host (D-042), not a measured result",
};

export const PROFILE: Preflight["profile"] = {
  id: "healthy-functional-check",
  title: "Healthy functional check",
  description:
    "Sends load through both Envoy gateways to the five service pods with every request class, then checks that all pods are Ready, every request was sent, each class's p99 is within its target, no request failed and every response names a current pod. No fault, no picker, no routing change.",
  target_context: "kind-graybench",
  namespace: "graybench",
  machine: "this Mac (Apple M5; kind on Docker with 4 CPUs, profile M4)",
  script: "tools/it/test_svc_healthy.sh",
  mode: "it",
  seed: 69011,
  rate_per_s: 50,
  duration_s: 60,
  warmup_s: 0,
  fault: "none",
  routing: "Envoy's own balancing (Envoy Gateway default); no picker in the path",
  output_dir: ".graybench-data/console-demo/<run id>/",
  creates: [
    "one loadgen Job and its ConfigMap in namespace graybench, deleted by the script when it ends",
  ],
  hard_limit_s: 900,
  label: LABEL,
  evidence: EVIDENCE,
  decision: { path: "progress-tracker.md", line: 283, line_end: null },
};

const CHECKS_OK: Preflight["checks"] = [
  ["host", "Mac development machine", "macOS host"],
  ["power", "On the charger", "Now drawing from 'AC Power'"],
  ["tools", "Tools installed", "pinned kubectl and tools/it/test_svc_healthy.sh present"],
  ["deploy", "Testbed deployed for this Mac", "profile m4, host mac-m5, no experiment overlay"],
  ["images", "Images built and deployed", "svc image graybench/svc:x is the deployed one"],
  ["cluster", "Cluster answers", "kind-graybench answered kubectl get"],
  ["workloads", "Workloads Ready", "5 of 5 svc pods Ready on the deployed image"],
  ["routing", "Baseline routing", "no EnvoyExtensionPolicy or BackendTrafficPolicy"],
  ["idle", "Nothing else running", "no console run, no runner run, no loadgen Job"],
].map(([id, title, detail]) => ({
  id: id ?? "",
  title: title ?? "",
  passed: true,
  detail: detail ?? "",
  recovery: null,
}));

export const PREFLIGHT_READY: Preflight = {
  generated_at: NOW,
  sources: [],
  profile: PROFILE,
  ready: true,
  refusal: null,
  checks: CHECKS_OK,
  active_run: null,
};

export const DEPLOY_COMMAND = "make deploy-testbed TESTBED_PROFILE=m4 TESTBED_HOST=mac-m5";

export const PREFLIGHT_REFUSED: Preflight = {
  ...PREFLIGHT_READY,
  ready: false,
  refusal: "Workloads Ready: 0 of 7 svc pods Ready (needs 5 of 5); postgres not Ready",
  checks: CHECKS_OK.map((c) =>
    c.id === "workloads"
      ? {
          ...c,
          passed: false,
          detail: "0 of 7 svc pods Ready (needs 5 of 5); postgres not Ready",
          recovery: {
            text: "Deploy the testbed with the Mac's profile M4, then check again.",
            command: DEPLOY_COMMAND,
          },
        }
      : c,
  ),
};

/** While a console run is in progress the server refuses a second start with exactly this check. */
export const PREFLIGHT_BUSY: Preflight = {
  ...PREFLIGHT_READY,
  ready: false,
  refusal: "Nothing else running: console run console-20261210t120000z-a1b2c3 is still running",
  checks: CHECKS_OK.map((c) =>
    c.id === "idle"
      ? {
          ...c,
          passed: false,
          detail: "console run console-20261210t120000z-a1b2c3 is still running",
          recovery: {
            text: "Wait for the other run to finish; the console never stops it.",
            command: null,
          },
        }
      : c,
  ),
  active_run: "console-20261210t120000z-a1b2c3",
};

export const RUNS_EMPTY: RunList = { generated_at: NOW, sources: [], runs: [], active_run: null };

const STEPS_DONE: Run["steps"] = [
  ["preflight", "Preflight"],
  ["pods", "Pod check"],
  ["load", "Load (50 req/s for 60 s)"],
  ["checks", "Result checks"],
  ["cleanup", "Cleanup"],
].map(([id, title]) => ({
  id: id as Run["steps"][number]["id"],
  title: title ?? "",
  state: "done" as const,
  started_at: NOW,
  detail: null,
}));

const BASE: Run = {
  run_id: "console-20261210t120000z-a1b2c3",
  profile_id: "healthy-functional-check",
  status: "running",
  label: LABEL,
  evidence: EVIDENCE,
  machine: PROFILE.machine,
  seed: 69011,
  rate_per_s: 50,
  planned_load_s: 60,
  started_at: at("2026-12-10T12:00:00.000000Z"),
  ended_at: null,
  elapsed_s: 30,
  elapsed_note: "API host wall clock: time since the console started the script",
  load_started_at: at("2026-12-10T12:00:08.000000Z"),
  script_run_id: "it-svc-healthy-20261210t120001z",
  exit_code: null,
  summary: null,
  failure: null,
  steps: STEPS_DONE.map((s) =>
    s.id === "load"
      ? { ...s, state: "active" as const }
      : s.id === "checks" || s.id === "cleanup"
        ? { ...s, state: "pending" as const, started_at: null }
        : s,
  ),
  checks: [{ name: "svc_pods", passed: true, detail: "5 svc pods Ready 2/2 (svc + toxiproxy)" }],
  results: null,
  cleanup: {
    state: "pending",
    detail: "checked when the script has ended",
    leftovers: [],
    commands: [],
  },
  output_dir: ".graybench-data/console-demo/console-20261210t120000z-a1b2c3/",
  log_tail: ["check svc_pods: PASS 5 svc pods Ready 2/2 (svc + toxiproxy)"],
};

const RESULTS: NonNullable<Run["results"]> = {
  window_s: [0, 60],
  window_clock: "loadgen_mono_us",
  rate_per_s: 50,
  achieved_rate_per_s: 50.17,
  scheduled: 3010,
  sent: 3010,
  requests: 3010,
  statuses: { "200": 3010 },
  classes: [
    {
      name: "read",
      requests: 1100,
      non2xx: 0,
      p50_ms: 0.4,
      p99_ms: 60.2,
      mean_ms: 3.1,
      max_ms: 90,
      target_ms: 100,
      p99_within_target: true,
    },
    {
      name: "list",
      requests: 1120,
      non2xx: 0,
      p50_ms: 30,
      p99_ms: 300.5,
      mean_ms: 36,
      max_ms: 400,
      target_ms: 250,
      p99_within_target: false,
    },
  ],
};

const CHECKS_FINAL: Run["checks"] = [
  { name: "svc_pods", passed: true, detail: "5 svc pods Ready 2/2 (svc + toxiproxy)" },
  { name: "job", passed: true, detail: "Complete on graybench-worker" },
  { name: "rate", passed: true, detail: "achieved 50.17 req/s" },
  { name: "slo", passed: true, detail: "every class within its SLO" },
  { name: "non2xx", passed: true, detail: "0 non-2xx" },
  { name: "pod_echo", passed: true, detail: "100 %" },
];

export const RUN_RUNNING: Run = BASE;

export const RUN_PASSED: Run = {
  ...BASE,
  status: "passed",
  ended_at: at("2026-12-10T12:01:40.000000Z"),
  elapsed_s: 100,
  exit_code: 0,
  summary: "PASS 6/6 checks",
  steps: STEPS_DONE,
  checks: CHECKS_FINAL,
  results: RESULTS,
  cleanup: {
    state: "confirmed",
    detail: "no loadgen Job remains in namespace graybench (kubectl get)",
    leftovers: [],
    commands: [],
  },
};

export const RUN_FAILED: Run = {
  ...RUN_PASSED,
  run_id: "console-20261210t110000z-d4e5f6",
  status: "failed",
  exit_code: 1,
  summary: "FAIL 1/6 checks failed: slo",
  failure: "the check reported FAIL 1/6 checks failed: slo",
  checks: CHECKS_FINAL.map((c) =>
    c.name === "slo" ? { ...c, passed: false, detail: "list p99 300.5 ms > 250 ms" } : c,
  ),
  steps: STEPS_DONE.map((s) => (s.id === "checks" ? { ...s, state: "failed" as const } : s)),
};

export const RUN_LEFTOVERS: Run = {
  ...RUN_PASSED,
  run_id: "console-20261210t100000z-0a0b0c",
  steps: STEPS_DONE.map((s) => (s.id === "cleanup" ? { ...s, state: "failed" as const } : s)),
  cleanup: {
    state: "leftovers",
    detail: "loadgen Job still present after the run: loadgen-it-svc-healthy-20261210t120001z",
    leftovers: ["loadgen-it-svc-healthy-20261210t120001z"],
    commands: [
      ".tools/bin/kubectl --context kind-graybench -n graybench delete job loadgen-it-svc-healthy-20261210t120001z --ignore-not-found",
      ".tools/bin/kubectl --context kind-graybench -n graybench delete configmap loadgen-it-svc-healthy-20261210t120001z --ignore-not-found",
    ],
  },
};

export function view(run: Run): RunView {
  return { generated_at: at("2026-12-10T12:00:30.000000Z"), sources: [], run };
}

export function list(...runs: Run[]): RunList {
  return {
    generated_at: NOW,
    sources: [],
    runs,
    active_run: runs.find((r) => r.status === "running")?.run_id ?? null,
  };
}
