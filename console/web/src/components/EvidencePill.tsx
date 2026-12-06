// Evidence pill (ui-context Amendment UI-A1): Simulator (dashed) · Real testbed (solid) ·
// Real testbed · dev host (solid, D-042) · Record (neutral). The exact level is in the tooltip.
import type { Schemas } from "../api/client";
import { Tooltip } from "./Tooltip";

type Info = Schemas["EvidenceInfo"];

function kind(level: Info["level"]): "sim" | "real" | "dev" | "record" {
  if (level === "SIM") return "sim";
  if (level === "K8S-dev") return "dev";
  if (level === "K8S" || level === "RFAULT" || level === "PROXY" || level === "SEP") return "real";
  return "record";
}

export function EvidencePill({ info }: { info: Info }) {
  const k = kind(info.level);
  return (
    <Tooltip content={`${info.tooltip} — evidence level ${info.level}`}>
      <button
        type="button"
        className="pill"
        data-kind={k}
        aria-label={`Evidence: ${info.label} (${info.level})`}
      >
        {info.label}
      </button>
    </Tooltip>
  );
}

/** A Record pill for panels built from project records (SRC). */
export const RECORD: Info = {
  level: "SRC",
  label: "Record",
  tooltip: "Source or documentation inspected (SRC)",
};
