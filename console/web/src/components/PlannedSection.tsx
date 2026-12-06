// A section whose screen is built by a later console task (M12.3 / M12.4, tasks C3 / C4): the
// planned state with the building milestone's prerequisite chain from /v1/milestones/{id}/chain.
// It shows no data.
import { useMilestoneChain } from "../api/queries";
import type { Section } from "../app/sections";
import { Panel } from "./Panel";
import { QueryView } from "./QueryView";
import { PlannedView } from "./StateView";

export function PlannedSection({ section }: { section: Section }) {
  const screen = section.screen;
  const query = useMilestoneChain(screen?.milestone ?? "");
  if (!screen) return null;
  return (
    <div className="screen">
      <div className="screen-head">
        <h1>{section.label}</h1>
      </div>
      <Panel title={`${section.label} screen`} id={`${section.id}-planned`}>
        <QueryView query={query} label={`${screen.milestone} chain`}>
          {(chain) => (
            <PlannedView
              title={`${section.label} — screen not built yet`}
              headingLevel={3}
              willShow={screen.willShow}
              building={chain.building_milestone}
              chain={chain.prerequisite_chain}
              task={screen.task}
            />
          )}
        </QueryView>
      </Panel>
    </div>
  );
}
