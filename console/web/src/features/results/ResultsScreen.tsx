import { PlannedSection } from "../../components/PlannedSection";
import { SECTIONS } from "../../app/sections";

/** Results: screen arrives with M12.3 (task C3); planned state until then. */
export function ResultsScreen() {
  const section = SECTIONS.find((s) => s.id === "results");
  return section ? <PlannedSection section={section} /> : null;
}
