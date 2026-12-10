// React Query hooks over the console API: caching, retries with backoff, polling. The only write is
// startTestbedRun (POST /v1/demo/runs, D-067 (4)); it is called from the confirmation dialog only.
import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import type { FixtureEnvelope, RecordedRun, RoutingProof, Simulation } from "../lib/fixtures";
import { POLL_MS } from "../lib/constants";
import { ApiError, api, unwrap, type Schemas } from "./client";

export type Testbed = Schemas["Testbed"];
export type Preflight = Schemas["DemoPreflight"];
export type DemoRun = Schemas["DemoRun"];
export type DemoRunView = Schemas["DemoRunView"];
export type DemoRunList = Schemas["DemoRunList"];
export type DemoCheck = Schemas["DemoCheck"];
export type RootIndex = Schemas["RootIndex"];

export const queryKeys = {
  root: ["root"] as const,
  testbed: ["testbed"] as const,
  preflight: ["demo", "preflight"] as const,
  runs: ["demo", "runs"] as const,
  run: (id: string) => ["demo", "runs", id] as const,
  fixture: (name: string) => ["demo-data", name] as const,
};

export function useRoot(): UseQueryResult<RootIndex> {
  return useQuery({ queryKey: queryKeys.root, queryFn: () => unwrap(api.GET("/")) });
}

export function useTestbed(): UseQueryResult<Testbed> {
  return useQuery({
    queryKey: queryKeys.testbed,
    queryFn: () => unwrap(api.GET("/v1/testbed")),
    refetchInterval: POLL_MS.testbed,
  });
}

export function usePreflight(): UseQueryResult<Preflight> {
  return useQuery({
    queryKey: queryKeys.preflight,
    queryFn: () => unwrap(api.GET("/v1/demo/preflight")),
    refetchInterval: POLL_MS.preflight,
  });
}

export function useDemoRuns(): UseQueryResult<DemoRunList> {
  return useQuery({
    queryKey: queryKeys.runs,
    queryFn: () => unwrap(api.GET("/v1/demo/runs")),
    refetchInterval: (query) => (query.state.data?.active_run ? POLL_MS.activeRun : POLL_MS.runs),
  });
}

export function useDemoRun(runId: string | null): UseQueryResult<DemoRunView> {
  return useQuery({
    queryKey: queryKeys.run(runId ?? ""),
    enabled: runId !== null,
    queryFn: () =>
      unwrap(api.GET("/v1/demo/runs/{run_id}", { params: { path: { run_id: runId ?? "" } } })),
    refetchInterval: (query) =>
      query.state.data?.run.status === "running" ? POLL_MS.activeRun : false,
  });
}

type FixtureName = "recorded-run" | "routing-proof" | "simulation";
type FixtureType = {
  "recorded-run": RecordedRun;
  "routing-proof": RoutingProof;
  simulation: Simulation;
};

export function useFixture<N extends FixtureName>(
  name: N,
): UseQueryResult<FixtureEnvelope<FixtureType[N]>> {
  return useQuery({
    queryKey: queryKeys.fixture(name),
    queryFn: async () => {
      const data = await unwrap(api.GET("/v1/demo-data/{name}", { params: { path: { name } } }));
      return data as unknown as FixtureEnvelope<FixtureType[N]>;
    },
    staleTime: Infinity, // committed files: they change only with a new commit
  });
}

/** The header the API requires on the one start request (console/api/app.py). */
export const START_ACTION_HEADER = { "X-GrayBench-Action": "start-testbed-run" } as const;
export const START_BODY = { profile: "healthy-functional-check", confirm: true } as const;

export type StartOutcome =
  | { kind: "started"; view: DemoRunView }
  | { kind: "conflict"; detail: string }
  | { kind: "refused"; detail: string; preflight: Preflight | null }
  | { kind: "error"; error: ApiError };

/** POST /v1/demo/runs with exactly {profile, confirm: true}; every run value is fixed by the server. */
export async function startTestbedRun(): Promise<StartOutcome> {
  let response: Response;
  try {
    response = await globalThis.fetch(
      new Request(`${globalThis.location?.origin ?? ""}/v1/demo/runs`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...START_ACTION_HEADER },
        body: JSON.stringify(START_BODY),
      }),
    );
  } catch (cause) {
    const message = cause instanceof Error ? cause.message : String(cause);
    return { kind: "error", error: new ApiError(`network error: ${message}`, null, null) };
  }
  const requestId = response.headers.get("x-request-id");
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }
  const detail =
    body && typeof body === "object" && "detail" in body && typeof body.detail === "string"
      ? body.detail
      : response.statusText;
  if (response.status === 202) return { kind: "started", view: body as DemoRunView };
  if (response.status === 409) return { kind: "conflict", detail };
  if (response.status === 412) {
    const preflight =
      body && typeof body === "object" && "preflight" in body
        ? (body.preflight as Preflight)
        : null;
    return { kind: "refused", detail, preflight };
  }
  return {
    kind: "error",
    error: new ApiError(`${response.status} ${detail}`, response.status, requestId),
  };
}
