// React Query hooks over the read-only API: caching, retries with backoff and age tracking.
import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import { POLL_MS } from "../lib/constants";
import { api, unwrap, type Schemas } from "./client";

export type Overview = Schemas["Overview"];
export type Testbed = Schemas["Testbed"];
export type ExperimentList = Schemas["ExperimentList"];
export type CurrentRun = Schemas["CurrentRun"];
export type PickerState = Schemas["PickerState"];
export type MilestoneChain = Schemas["MilestoneChain"];
export type Series = Schemas["Series"];

export const queryKeys = {
  overview: ["overview"] as const,
  testbed: ["testbed"] as const,
  experiments: ["experiments"] as const,
  currentRun: ["runs", "current"] as const,
  picker: ["picker", "state"] as const,
  chain: (id: string) => ["milestones", id, "chain"] as const,
  series: (runId: string) => ["runs", runId, "series", "p99", "1s"] as const,
};

export function useOverview(): UseQueryResult<Overview> {
  return useQuery({
    queryKey: queryKeys.overview,
    queryFn: () => unwrap(api.GET("/v1/overview")),
    refetchInterval: POLL_MS.overview,
  });
}

export function useTestbed(): UseQueryResult<Testbed> {
  return useQuery({
    queryKey: queryKeys.testbed,
    queryFn: () => unwrap(api.GET("/v1/testbed")),
    refetchInterval: POLL_MS.testbed,
  });
}

export function useExperiments(): UseQueryResult<ExperimentList> {
  return useQuery({
    queryKey: queryKeys.experiments,
    queryFn: () => unwrap(api.GET("/v1/experiments")),
    refetchInterval: POLL_MS.experiments,
  });
}

export function useCurrentRun(): UseQueryResult<CurrentRun> {
  return useQuery({
    queryKey: queryKeys.currentRun,
    queryFn: () => unwrap(api.GET("/v1/runs/current")),
    refetchInterval: POLL_MS.currentRun,
  });
}

export function usePickerState(): UseQueryResult<PickerState> {
  return useQuery({
    queryKey: queryKeys.picker,
    queryFn: () => unwrap(api.GET("/v1/picker/state")),
    refetchInterval: POLL_MS.records,
  });
}

export function useMilestoneChain(taskId: string): UseQueryResult<MilestoneChain> {
  return useQuery({
    queryKey: queryKeys.chain(taskId),
    queryFn: () =>
      unwrap(api.GET("/v1/milestones/{task_id}/chain", { params: { path: { task_id: taskId } } })),
    refetchInterval: POLL_MS.records,
  });
}

export function useRunSeries(runId: string | null): UseQueryResult<Series> {
  return useQuery({
    queryKey: queryKeys.series(runId ?? ""),
    enabled: runId !== null,
    queryFn: () =>
      unwrap(
        api.GET("/v1/runs/{run_id}/series", {
          params: { path: { run_id: runId ?? "" }, query: { metric: "p99", bin: "1s" } },
        }),
      ),
    staleTime: Infinity, // a completed run's series does not change
  });
}
