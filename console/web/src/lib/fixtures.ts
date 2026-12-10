// Types of the committed demo fixtures (console/demo-data/CONTRACT.md, graybench.console.demo-data/1),
// served verbatim by GET /v1/demo-data/{name}. The API types the payload as JSON; these interfaces
// describe what the contract guarantees and are checked against the real files in the tests.

export interface RecordedClass {
  name: string;
  slo_ms: number;
  target_mean_ms: number | null;
  window: {
    n: number;
    non2xx: number;
    mean_ms: number | null;
    p50_ms: number | null;
    p99_ms: number | null;
    max_ms: number | null;
  };
}

export interface RecordedRun {
  contract: string;
  kind: "recorded_run";
  label: "Recorded run";
  run: {
    run_id: string;
    date: string;
    machine: string;
    seed: number;
    routing: string;
    rate_per_s: number;
    duration_s: number;
    warmup_s: number;
    measured_window_s: [number, number];
    sent: number;
    counts_by_status: Record<string, number>;
    selection: { words: string; rank: number; of: number; cpu_ms_per_request: number };
    checks_passed: { passed: number; of: number };
  };
  classes: RecordedClass[];
  gateways: { id: string; pod: string; node: string; cpu_limit_m: number }[];
  pods: { uid: string; name: string; node: string; cpu_limit_m: number }[];
  other_pods: { role: string; name: string; node: string; cpu_limit_m: number }[];
  requests: {
    units: Record<string, string>;
    columns: {
      t_send_us: number[];
      latency_us: number[];
      class: number[];
      gateway: number[];
      pod: number[];
      status: number[];
      lid: string[];
    };
  };
  per_second: {
    bin: string;
    cpu_source: string;
    classes: {
      n: Record<string, number[]>;
      p50_ms: Record<string, (number | null)[]>;
      p99_ms: Record<string, (number | null)[]>;
    };
    pod_cpu_cores: Record<string, (number | null)[]>;
  };
}

export interface RoutingCheck {
  name: string;
  result: "PASS" | "FAIL";
  detail: string;
}

export interface RoutingProof {
  contract: string;
  kind: "routing_proof";
  label: "Recorded run";
  machine: string;
  note: string;
  picker: string;
  tests: {
    test: string;
    title: string;
    run_id: string;
    date: string;
    passed: number;
    checks: RoutingCheck[];
    notes: string[];
    loadgen?: { seed: number; sent: number; rate_per_s: number; image_tag: string };
    dispatch?: { evaluated: number; matched: number };
  }[];
}

export interface SimulationVs {
  pct: number;
  lo: number;
  hi: number;
  wins: number;
  n: number;
}

export interface Simulation {
  contract: string;
  kind: "simulation";
  label: "Simulation";
  study: string;
  metric: { id: string; words: string; unit: string };
  effect: string;
  regret: string;
  arms: { id: string; name: string }[];
  subject: string;
  scenarios: {
    id: string;
    role: "control" | "fault";
    description: string;
    np99_aff: Record<string, number>;
    regret: Record<string, number>;
    vs: Record<string, SimulationVs>;
  }[];
  worst_case_regret: Record<string, { value: number; lo: number; hi: number; scenario: string }>;
}

export interface FixtureEnvelope<T> {
  name: string;
  label: string | null;
  sha256: string;
  matches_manifest: boolean | null;
  generated_at: { value: string; clock: string };
  fixture: T;
}
