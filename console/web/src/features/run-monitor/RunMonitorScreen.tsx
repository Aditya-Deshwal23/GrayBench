import { PlannedSection } from "../../components/PlannedSection";
import { SECTIONS } from "../../app/sections";

/** Run monitor: screen arrives with M12.4 (task C3); planned state until then. */
export function RunMonitorScreen() {
  const section = SECTIONS.find((s) => s.id === "run-monitor");
  return section ? <PlannedSection section={section} /> : null;
}
