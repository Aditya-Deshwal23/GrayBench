// The label of the kind of data (ui-context Amendments UI-A2, UI-A3): Recorded run, Simulation,
// Testbed run, Live observation, Configured, Coming later. Shape and text differ, not only colour.
export type DataKind = "recorded" | "simulation" | "testbed" | "live" | "configured" | "later";

const TEXT: Record<DataKind, string> = {
  recorded: "Recorded run",
  simulation: "Simulation",
  testbed: "Testbed run",
  live: "Live observation",
  configured: "Configured",
  later: "Coming later",
};

export function Tag({ kind, title }: { kind: DataKind; title?: string }) {
  return (
    <span className="tag" data-kind={kind} title={title}>
      {TEXT[kind]}
    </span>
  );
}
