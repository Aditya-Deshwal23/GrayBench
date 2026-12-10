// What a testbed run will do, exactly as the server fixes it (GET /v1/demo/preflight → profile).
import type { Preflight } from "../../api/queries";
import { KeyValueList } from "../../components/KeyValueList";
import { formatClock, formatNumber } from "../../lib/format";

type Profile = Preflight["profile"];

export function profileItems(p: Profile) {
  return [
    { label: "Check", value: p.title },
    { label: "Target cluster", value: <code>{p.target_context}</code> },
    { label: "Namespace", value: <code>{p.namespace}</code> },
    { label: "Machine", value: p.machine },
    {
      label: "Load",
      value: `${formatNumber(p.rate_per_s)} requests/s for ${formatNumber(p.duration_s)} s`,
    },
    { label: "Warm-up", value: p.warmup_s > 0 ? `${formatNumber(p.warmup_s)} s` : "none" },
    { label: "Seed", value: <code>{p.seed}</code> },
    { label: "Fault", value: p.fault === "none" ? "none — no fault is injected" : p.fault },
    { label: "Routing", value: p.routing },
    { label: "Creates", value: p.creates.join("; ") },
    { label: "Writes", value: <code>{p.output_dir}</code> },
    { label: "Stops by itself after", value: `${formatClock(p.hard_limit_s)} min (hard limit)` },
    { label: "Script", value: <code>{p.script}</code> },
  ];
}

export function ProfileFacts({ profile }: { profile: Profile }) {
  return (
    <>
      <p>{profile.description}</p>
      <KeyValueList items={profileItems(profile)} label="What the run will do" />
    </>
  );
}
