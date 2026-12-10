// The preflight: each check passed, refused or not checked, in plain words, with the terminal
// command that fixes a refusal (copy only — the console never runs it).
import { SyncIcon } from "@primer/octicons-react";
import type { UseQueryResult } from "@tanstack/react-query";
import type { Preflight } from "../../api/queries";
import { Badge, StateIcon } from "../../components/Badge";
import { CopyCommand } from "../../components/CopyCommand";
import { FreshnessIndicator } from "../../components/FreshnessIndicator";
import { Panel } from "../../components/Panel";
import { ErrorView, LoadingView } from "../../components/StateView";
import { ICON_PX, POLL_MS } from "../../lib/constants";
import { checkState } from "./words";

export function PreflightPanel({ query }: { query: UseQueryResult<Preflight> }) {
  const data = query.data;
  return (
    <Panel
      id="preflight"
      title="Preflight"
      tools={
        <>
          {data ? (
            <FreshnessIndicator
              at={data.generated_at.value}
              periodMs={POLL_MS.preflight}
              label="checked"
            />
          ) : null}
          <button
            type="button"
            className="btn btn-quiet"
            onClick={() => void query.refetch()}
            disabled={query.isFetching}
          >
            <SyncIcon size={ICON_PX} aria-hidden="true" />
            Check again
          </button>
        </>
      }
    >
      {data ? (
        <>
          <div className="row" role="status">
            {data.ready ? (
              <Badge tone="ok" label="Ready: every check passed" />
            ) : (
              <Badge tone="critical" label="Refused" />
            )}
            {data.refusal ? <span className="muted">{data.refusal}</span> : null}
          </div>
          <ul className="checklist" aria-label="Preflight checks">
            {data.checks.map((check) => {
              const { state, word } = checkState(check.passed);
              return (
                <li key={check.id}>
                  <StateIcon state={state} word={word} />
                  <strong>{check.title}</strong>
                  <div className="why">
                    <span className={check.passed === true ? "muted" : undefined}>
                      {check.detail}
                    </span>
                    {check.recovery ? (
                      <>
                        <span className="small">{check.recovery.text}</span>
                        {check.recovery.command ? (
                          <CopyCommand command={check.recovery.command} label="fix command" />
                        ) : null}
                      </>
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ul>
          <p className="small faint">
            Reads local files, the power source and the cluster (kubectl get only). Nothing here
            changes the testbed.
          </p>
        </>
      ) : query.isError ? (
        <ErrorView title="The preflight" error={query.error} onRetry={() => void query.refetch()} />
      ) : (
        <LoadingView label="the preflight" />
      )}
    </Panel>
  );
}
