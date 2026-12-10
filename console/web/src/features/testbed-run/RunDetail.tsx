// One console testbed run: status, steps, the script's own checks, its results, the cleanup check,
// the log tail and the files it came from. Everything is the API's record of that run; a failed,
// stopped or interrupted run is shown as such, never as a success.
import type { DemoRunView } from "../../api/queries";
import { Badge, StateIcon, type StepState } from "../../components/Badge";
import { CopyCommand } from "../../components/CopyCommand";
import { KeyValueList } from "../../components/KeyValueList";
import { Panel } from "../../components/Panel";
import { Tag } from "../../components/Tag";
import { DIGITS, MS_PER_S } from "../../lib/constants";
import { formatDateTime, formatInt, formatMs, formatNumber, shortHash } from "../../lib/format";
import { parseIso } from "../../lib/time";
import { CLEANUP_WORD, STATUS, STEP_WORD, isRunStatus } from "./words";

type Run = DemoRunView["run"];

function headline(run: Run): string {
  const active = run.steps.find((s) => s.state === "active");
  switch (run.status) {
    case "running":
      return active ? `${active.title} in progress` : "Starting";
    case "passed":
      return `The check reported ${run.summary ?? "PASS"}`;
    default:
      return run.failure ?? run.summary ?? "The run did not finish";
  }
}

function loadSeconds(view: DemoRunView): number | null {
  const start = parseIso(view.run.load_started_at?.value);
  const now = parseIso(view.generated_at.value);
  if (start === null || now === null) return null;
  return Math.max(0, Math.round((now - start) / MS_PER_S));
}

export function RunDetail({ view }: { view: DemoRunView }) {
  const run = view.run;
  const status = isRunStatus(run.status) ? STATUS[run.status] : STATUS.interrupted;
  const load = run.steps.find((s) => s.id === "load");
  const loadFor = load?.state === "active" ? loadSeconds(view) : null;
  return (
    <Panel
      id="run-detail"
      title={`Run ${run.run_id}`}
      tag={<Tag kind="testbed" title={run.label} />}
      tools={<Badge tone={status.tone} label={status.word} />}
    >
      <div className="status-line" data-tone={status.tone} role="status" aria-live="polite">
        <strong>{status.word}</strong>
        <span>{headline(run)}</span>
        {run.status === "running" && run.elapsed_s !== null ? (
          <span className="muted small" title={run.elapsed_note}>
            {formatInt(run.elapsed_s)} s since start
            {loadFor !== null
              ? `; load running ${formatInt(Math.min(loadFor, run.planned_load_s))} s of ${formatInt(run.planned_load_s)} s`
              : ""}
          </span>
        ) : null}
      </div>
      <p className="small muted">{run.label}.</p>
      <KeyValueList
        label="Run facts"
        items={[
          { label: "Started", value: formatDateTime(run.started_at.value) },
          {
            label: "Ended",
            value: run.ended_at ? formatDateTime(run.ended_at.value) : null,
            reason: "still running",
          },
          { label: "Machine", value: run.machine },
          {
            label: "Load",
            value: `${formatNumber(run.rate_per_s)} requests/s for ${formatInt(run.planned_load_s)} s, seed ${run.seed}`,
          },
          {
            label: "Script run id",
            value: run.script_run_id ? <code>{run.script_run_id}</code> : null,
            reason: "the script has not started its load yet, or stopped before it",
          },
          {
            label: "Exit code",
            value: run.exit_code !== null ? <code>{run.exit_code}</code> : null,
            reason: run.status === "running" ? "still running" : "not known for this run",
          },
        ]}
      />

      <h3>Steps</h3>
      <ol className="steps" aria-label="Steps of the run">
        {run.steps.map((step) => {
          const state = step.state as StepState;
          return (
            <li key={step.id}>
              <StateIcon state={state} word={STEP_WORD[state]} />
              <strong>{step.title}</strong>
              <div className="why">
                <span className="muted">{STEP_WORD[state]}</span>
                {step.detail ? <span className="small">{step.detail}</span> : null}
              </div>
            </li>
          );
        })}
      </ol>

      {run.checks.length ? (
        <>
          <h3>Checks reported by the script</h3>
          <ul className="checklist" aria-label="Checks reported by the script">
            {run.checks.map((c) => (
              <li key={c.name}>
                <StateIcon state={c.passed ? "done" : "failed"} word={c.passed ? "pass" : "fail"} />
                <strong>
                  <code>{c.name}</code> {c.passed ? "PASS" : "FAIL"}
                </strong>
                <span className="why small">{c.detail}</span>
              </li>
            ))}
          </ul>
        </>
      ) : null}

      {run.results ? <Results run={run} /> : null}

      <h3>Cleanup</h3>
      <div className="row">
        <StateIcon
          state={
            run.cleanup.state === "confirmed"
              ? "done"
              : run.cleanup.state === "pending"
                ? "pending"
                : "failed"
          }
          word={CLEANUP_WORD[run.cleanup.state] ?? run.cleanup.state}
          decorative
        />
        <strong>{CLEANUP_WORD[run.cleanup.state] ?? run.cleanup.state}</strong>
        <span className="muted">{run.cleanup.detail}</span>
      </div>
      {run.cleanup.commands.length ? (
        <div className="stack">
          <p className="small">Run these in a terminal; the console does not run them:</p>
          {run.cleanup.commands.map((c) => (
            <CopyCommand key={c} command={c} label="cleanup command" />
          ))}
        </div>
      ) : null}

      <h3 id="log-title">Script output (last lines)</h3>
      {run.log_tail.length ? (
        // A focusable, scrollable log region (keyboard users scroll it with the arrow keys).
        // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex
        <pre className="log" role="log" aria-labelledby="log-title" tabIndex={0}>
          {run.log_tail.join("\n")}
        </pre>
      ) : (
        <p className="muted">No output yet.</p>
      )}

      <h3>Where this comes from</h3>
      <ul className="small muted">
        <li>
          Folder <code>{run.output_dir}</code> on this machine (not committed)
        </li>
        {view.sources.map((s) => (
          <li key={s.path}>
            <code>{s.path}</code> {s.sha256 ? `SHA-256 ${shortHash(s.sha256)}` : ""}
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function Results({ run }: { run: Run }) {
  const r = run.results;
  if (!r) return null;
  const [from, to] = r.window_s;
  return (
    <>
      <h3>Results of this run</h3>
      <p className="small muted">
        The script's own report over the measured window [{formatNumber(from)}, {formatNumber(to)})
        s of the load generator's clock: achieved {formatNumber(r.achieved_rate_per_s, DIGITS.rate)}{" "}
        of {formatNumber(r.rate_per_s)} requests/s; sent {formatInt(r.sent)} of{" "}
        {formatInt(r.scheduled)} scheduled. Latency is client-side over answered requests (nearest
        rank). A functional check on the development machine — not a measurement.
      </p>
      <div className="table-scroll">
        <table>
          <caption className="visually-hidden">Per-class results of run {run.run_id}</caption>
          <thead>
            <tr>
              <th scope="col">Class</th>
              <th scope="col" className="num">
                Requests
              </th>
              <th scope="col" className="num">
                Not 2xx
              </th>
              <th scope="col" className="num">
                p50 (ms)
              </th>
              <th scope="col" className="num">
                p99 (ms)
              </th>
              <th scope="col" className="num">
                Target (ms)
              </th>
              <th scope="col">p99 within target</th>
            </tr>
          </thead>
          <tbody>
            {r.classes.map((c) => (
              <tr key={c.name}>
                <th scope="row">{c.name}</th>
                <td className="num">{formatInt(c.requests)}</td>
                <td className="num">{formatInt(c.non2xx)}</td>
                <td className="num">{formatMs(c.p50_ms)}</td>
                <td className={c.p99_within_target === false ? "num over" : "num"}>
                  {formatMs(c.p99_ms)}
                </td>
                <td className="num">{formatInt(c.target_ms)}</td>
                <td>
                  {c.p99_within_target === null ? "—" : c.p99_within_target ? "yes" : "no — over"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
