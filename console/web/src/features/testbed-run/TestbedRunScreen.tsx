// Testbed run (D-067 (4); ui-context Amendment UI-A3): start one fresh healthy functional check on
// this Mac's kind testbed, watch it and read its result. The button is the console's only action;
// it opens a confirmation and starts nothing by itself; nothing starts on page load.
import { RocketIcon } from "@primer/octicons-react";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import {
  queryKeys,
  startTestbedRun,
  useDemoRun,
  useDemoRuns,
  usePreflight,
  type StartOutcome,
} from "../../api/queries";
import { Badge } from "../../components/Badge";
import { Panel } from "../../components/Panel";
import { EmptyView, ErrorView, LoadingView } from "../../components/StateView";
import { Tag } from "../../components/Tag";
import { ICON_PX, RUN_LIST_MAX } from "../../lib/constants";
import { formatDateTime } from "../../lib/format";
import { PreflightPanel } from "./PreflightPanel";
import { ProfileFacts } from "./ProfileFacts";
import { RunDetail } from "./RunDetail";
import { StartDialog } from "./StartDialog";
import { STATUS, isRunStatus } from "./words";

function OutcomeNote({ outcome }: { outcome: StartOutcome | null }) {
  if (!outcome || outcome.kind === "started") return null;
  const text =
    outcome.kind === "conflict"
      ? `Not started: ${outcome.detail}. The console runs one testbed run at a time.`
      : outcome.kind === "refused"
        ? `Not started: the preflight refused (${outcome.detail}). See the checks below.`
        : `Not started: ${outcome.error.message}${outcome.error.requestId ? ` (request id ${outcome.error.requestId})` : ""}.`;
  return (
    <div className="status-line" data-tone="critical" role="alert">
      <strong>Not started</strong>
      <span>{text.replace(/^Not started: /, "")}</span>
    </div>
  );
}

export function TestbedRunScreen() {
  const client = useQueryClient();
  const preflight = usePreflight();
  const runs = useDemoRuns();
  const [chosen, setChosen] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [starting, setStarting] = useState(false);
  const [outcome, setOutcome] = useState<StartOutcome | null>(null);

  const list = runs.data?.runs ?? [];
  const active = runs.data?.active_run ?? null;
  const shownId = chosen ?? active ?? list[0]?.run_id ?? null;
  const shown = useDemoRun(shownId);
  const profile = preflight.data?.profile;
  const canStart = Boolean(preflight.data?.ready) && !active && !starting;
  // A run that is in progress, or one the user started or picked here, is what they are watching:
  // it comes before the preflight, so its progress is visible without scrolling.
  const runFirst = active !== null || chosen !== null;
  const runSection =
    shownId === null ? (
      <Panel id="run-detail" title="Runs from this console" tag={<Tag kind="testbed" />}>
        <EmptyView
          title="No testbed run yet"
          sentence="When every preflight check passes, Start testbed run opens a confirmation; the run then appears here with its steps, checks, results, cleanup and log."
        />
      </Panel>
    ) : shown.data ? (
      <RunDetail view={shown.data} />
    ) : shown.isError ? (
      <ErrorView title="The run" error={shown.error} onRetry={() => void shown.refetch()} />
    ) : (
      <LoadingView label="the run" />
    );

  const confirm = async () => {
    setStarting(true);
    const result = await startTestbedRun();
    setStarting(false);
    setDialogOpen(false);
    setOutcome(result);
    if (result.kind === "started") {
      client.setQueryData(queryKeys.run(result.view.run.run_id), result.view);
      setChosen(result.view.run.run_id);
    } else if (result.kind === "refused" && result.preflight) {
      client.setQueryData(queryKeys.preflight, result.preflight);
    }
    void client.invalidateQueries({ queryKey: queryKeys.runs });
    void client.invalidateQueries({ queryKey: queryKeys.preflight });
  };

  return (
    <div className="page">
      <div className="page-head">
        <h1>Testbed run</h1>
        <Tag kind="testbed" />
        <p className="lead">
          Start one fresh healthy functional check on this Mac's kind testbed and watch it end to
          end. It is a development-machine check that the testbed works — not a measurement, never
          experiment data. One run at a time; nothing starts until you confirm.
        </p>
      </div>
      <OutcomeNote outcome={outcome} />
      <div className="cols-main-side">
        <div className="stack">
          <Panel
            id="profile"
            title="What a run does"
            tools={
              <button
                type="button"
                className="btn btn-primary"
                disabled={!canStart}
                aria-disabled={!canStart}
                aria-describedby="start-why"
                onClick={() => setDialogOpen(true)}
              >
                <RocketIcon size={ICON_PX} aria-hidden="true" />
                Start testbed run…
              </button>
            }
          >
            <p id="start-why" className="small muted" role="status">
              {active
                ? `Run ${active} is running; a new run can start when it has ended.`
                : preflight.data?.ready
                  ? "Every preflight check passed. Starting asks for confirmation first."
                  : preflight.data
                    ? "Start is available when every preflight check below passes."
                    : "Checking whether a run can start…"}
            </p>
            {profile ? (
              <ProfileFacts profile={profile} />
            ) : preflight.isError ? (
              <ErrorView
                title="The run profile"
                error={preflight.error}
                onRetry={() => void preflight.refetch()}
              />
            ) : (
              <LoadingView label="the run profile" />
            )}
          </Panel>
          {runFirst ? runSection : null}
          <PreflightPanel query={preflight} />
          {runFirst ? null : runSection}
        </div>
        <Panel id="run-list" title="Earlier runs from this console" flush>
          {runs.isError ? (
            <ErrorView
              title="The run list"
              error={runs.error}
              onRetry={() => void runs.refetch()}
            />
          ) : !runs.data ? (
            <LoadingView label="the run list" />
          ) : list.length === 0 ? (
            <p className="muted panel-body">None yet on this machine.</p>
          ) : (
            <ul className="runlist" aria-label="Earlier runs">
              {list.slice(0, RUN_LIST_MAX).map((r) => {
                const status = isRunStatus(r.status) ? STATUS[r.status] : STATUS.interrupted;
                return (
                  <li key={r.run_id}>
                    <button
                      type="button"
                      aria-current={r.run_id === shownId ? "true" : undefined}
                      onClick={() => setChosen(r.run_id)}
                    >
                      <code className="small">{r.run_id}</code>
                      <Badge tone={status.tone} label={status.word} />
                      <span className="small faint">{formatDateTime(r.started_at.value)}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </Panel>
      </div>
      {profile ? (
        <StartDialog
          open={dialogOpen}
          onOpenChange={setDialogOpen}
          profile={profile}
          starting={starting}
          onConfirm={() => void confirm()}
        />
      ) : null}
    </div>
  );
}
