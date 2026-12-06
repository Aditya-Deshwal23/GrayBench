import { PlannedSection } from "../../components/PlannedSection";
import { SECTIONS } from "../../app/sections";

/** Audit: screen arrives with M12.4 (task C4); planned state until then. */
export function AuditScreen() {
  const section = SECTIONS.find((s) => s.id === "audit");
  return section ? <PlannedSection section={section} /> : null;
}
