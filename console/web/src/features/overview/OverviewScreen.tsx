// Overview (g o): "is the testbed healthy and what is happening now?" (design language §5.1).
import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { queryKeys, useOverview } from "../../api/queries";
import { useRunStream } from "../../api/stream";
import { EvidencePill, RECORD } from "../../components/EvidencePill";
import { Panel } from "../../components/Panel";
import { ProvenanceChip } from "../../components/Provenance";
import { QueryView } from "../../components/QueryView";
import { POLL_MS } from "../../lib/constants";
import { CurrentRunPanel } from "./CurrentRun";
import { GateRail } from "./GateRail";
import {
  EvidencePanel,
  GateAPanel,
  HostsPanel,
  LatestRunsPanel,
  MilestonesPanel,
  RepositoryPanel,
} from "./RecordPanels";
import { TestbedHealth } from "./TestbedHealth";

/** Live: every run_state event from the SSE stream refreshes the run panels at once. */
function useLiveRunRefresh() {
  const client = useQueryClient();
  const stream = useRunStream();
  const lastRunState = [...stream.events].reverse().find((e) => e.type === "run_state")?.seq;
  useEffect(() => {
    if (lastRunState === undefined) return;
    void client.invalidateQueries({ queryKey: queryKeys.currentRun });
    void client.invalidateQueries({ queryKey: queryKeys.overview });
  }, [client, lastRunState]);
}

export function OverviewScreen() {
  const query = useOverview();
  useLiveRunRefresh();
  return (
    <div className="screen">
      <div className="screen-head">
        <h1>Overview</h1>
        <span className="muted">Is the testbed healthy, and what is happening now?</span>
      </div>
      <QueryView query={query} label="overview">
        {(data) => (
          <>
            <Panel
              title="Gate rail"
              id="gate-rail"
              pill={<EvidencePill info={RECORD} />}
              provenance={
                <ProvenanceChip
                  source="records"
                  generatedAt={data.generated_at}
                  periodMs={POLL_MS.overview}
                  sources={data.sources}
                  title="Gate rail"
                />
              }
              flush
            >
              <GateRail gates={data.gates} />
            </Panel>
            <div className="grid-2">
              <TestbedHealth />
              <CurrentRunPanel />
            </div>
            <div className="grid-2">
              <MilestonesPanel data={data} />
              <LatestRunsPanel data={data} />
            </div>
            <div className="grid-2">
              <GateAPanel data={data} />
              <RepositoryPanel data={data} />
            </div>
            <div className="grid-2">
              <HostsPanel data={data} />
              <EvidencePanel data={data} />
            </div>
          </>
        )}
      </QueryView>
    </div>
  );
}
