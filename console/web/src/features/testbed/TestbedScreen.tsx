import { PlannedSection } from "../../components/PlannedSection";
import { SECTIONS } from "../../app/sections";

/** Testbed: screen arrives with M12.4 (task C3); planned state until then. */
export function TestbedScreen() {
  const section = SECTIONS.find((s) => s.id === "testbed");
  return section ? <PlannedSection section={section} /> : null;
}
