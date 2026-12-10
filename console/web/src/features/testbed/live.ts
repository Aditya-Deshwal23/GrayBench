// Summaries of the live topology (GET /v1/testbed → live; kubectl get only). Counts only what the
// API observed; "Ready" = every container ready and the pod Running.
import type { Testbed } from "../../api/queries";

type Pod = Testbed["live"]["pods"][number];

export function podReady(pod: Pod): boolean {
  const [ready, total] = pod.ready.split("/");
  return pod.phase === "Running" && ready !== undefined && ready === total && ready !== "0";
}

export function appOf(pod: Pod): string {
  return (
    pod.app_labels["app.kubernetes.io/name"] ??
    pod.app_labels["app.kubernetes.io/component"] ??
    pod.app_labels["app"] ??
    ""
  );
}

export function isEnvoy(pod: Pod): boolean {
  return pod.namespace === "envoy-gateway-system" && pod.name.startsWith("envoy-graybench-");
}

export interface LiveSummary {
  answering: boolean;
  nodesReady: number;
  nodes: number;
  svcReady: number;
  svc: number;
  envoyReady: number;
  envoy: number;
  others: { name: string; ready: boolean }[];
  routes: number;
}

export function summarize(live: Testbed["live"]): LiveSummary {
  const pods = live.pods;
  const svc = pods.filter((p) => p.namespace === "graybench" && appOf(p) === "svc");
  const envoy = pods.filter(isEnvoy);
  const others = ["depstub", "postgres", "picker"].flatMap((name) => {
    const found = pods.filter((p) => p.namespace === "graybench" && appOf(p) === name);
    return found.length ? [{ name, ready: found.some(podReady) }] : [];
  });
  return {
    answering: live.availability === "available" || live.availability === "partial",
    nodesReady: live.nodes.filter((n) => n.ready === true).length,
    nodes: live.nodes.length,
    svcReady: svc.filter(podReady).length,
    svc: svc.length,
    envoyReady: envoy.filter(podReady).length,
    envoy: envoy.length,
    others,
    routes: live.httproutes.length,
  };
}
