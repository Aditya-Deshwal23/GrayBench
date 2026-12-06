import { PlannedSection } from "../../components/PlannedSection";
import { SECTIONS } from "../../app/sections";

/** Experiments: screen arrives with M12.3 (task C3); planned state until then. */
export function ExperimentsScreen() {
  const section = SECTIONS.find((s) => s.id === "experiments");
  return section ? <PlannedSection section={section} /> : null;
}
