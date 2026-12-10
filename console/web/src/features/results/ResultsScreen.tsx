// Results, separated by kind (UI-A2, UI-A3): Simulation (frozen simulator), Recorded run (a healthy
// run recorded earlier) and Testbed runs from this console. No table mixes kinds; each section
// carries its label. No real fault-effect numbers appear before the realism study (UI-A2).
import { useDemoRuns, useFixture, type DemoRun } from "../../api/queries";
import { DataTable, type ColumnSpec } from "../../components/DataTable";
import { Panel } from "../../components/Panel";
import { ErrorView, LoadingView } from "../../components/StateView";
import { Tag } from "../../components/Tag";
import { DIGITS, LATEST_RUNS } from "../../lib/constants";
import type { RecordedClass, Simulation } from "../../lib/fixtures";
import { formatDate, formatDateTime, formatInt, formatMs, formatNumber } from "../../lib/format";
import { STATUS, isRunStatus } from "../testbed-run/words";

type Scenario = Simulation["scenarios"][number];

function SimulationSection() {
  const fixture = useFixture("simulation");
  const sim = fixture.data?.fixture;
  if (!sim) {
    return (
      <Panel id="sim" title="Simulation" tag={<Tag kind="simulation" />}>
        {fixture.isError ? (
          <ErrorView title="The simulation results" error={fixture.error} />
        ) : (
          <LoadingView label="the simulation results" />
        )}
      </Panel>
    );
  }
  const columns: ColumnSpec<Scenario>[] = [
    { id: "description", header: "Scenario", wrap: true, value: (s) => s.description },
    { id: "role", header: "Kind", value: (s) => (s.role === "control" ? "no fault" : "fault") },
    ...sim.arms.map((arm) => ({
      id: arm.id,
      header: arm.name,
      unit: sim.metric.unit,
      numeric: true,
      wrap: true,
      value: (s: Scenario) => s.np99_aff[arm.id] ?? null,
      render: (s: Scenario) => formatNumber(s.np99_aff[arm.id] ?? null, DIGITS.regret),
    })),
  ];
  const wcr = sim.arms.map((arm) => ({ arm, row: sim.worst_case_regret[arm.id] }));
  const scenarioWords = (id: string) => sim.scenarios.find((s) => s.id === id)?.description ?? id;
  return (
    <Panel
      id="sim"
      title="Simulation: the GrayBench picker against native balancers"
      tag={<Tag kind="simulation" />}
    >
      <p className="muted">
        {sim.study}. Frozen simulator results — never real traffic. The metric is {sim.metric.words}{" "}
        ({sim.metric.unit}).
      </p>
      <h3>Worst case over all scenarios</h3>
      <div className="table-scroll">
        <table>
          <caption className="visually-hidden">Worst-case regret per policy (simulation)</caption>
          <thead>
            <tr>
              <th scope="col">Policy</th>
              <th scope="col" className="num">
                Worst-case regret (× best)
              </th>
              <th scope="col" className="num">
                95 % interval
              </th>
              <th scope="col">In scenario</th>
            </tr>
          </thead>
          <tbody>
            {wcr.map(({ arm, row }) => (
              <tr key={arm.id}>
                <th scope="row" className="wrap">
                  {arm.name}
                </th>
                <td className="num">{formatNumber(row?.value ?? null, DIGITS.regret)}</td>
                <td className="num">
                  {row
                    ? `${formatNumber(row.lo, DIGITS.regret)} to ${formatNumber(row.hi, DIGITS.regret)}`
                    : "—"}
                </td>
                <td className="wrap">{row ? scenarioWords(row.scenario) : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="small muted">Regret: {sim.regret}.</p>
      <h3>Per scenario</h3>
      <DataTable
        caption={`Simulation: ${sim.metric.words}, scenario mean per policy`}
        columns={columns}
        rows={sim.scenarios}
        rowId={(s) => s.id}
        empty={{ sentence: "The simulation fixture has no scenarios." }}
      />
      <p className="small faint">
        From <code>console/demo-data/v1/simulation.json</code>, extracted from the frozen simulator
        results; SHA-256 checked against its manifest
        {fixture.data?.matches_manifest === true ? " (equal)" : ""}.
      </p>
    </Panel>
  );
}

function RecordedSection() {
  const fixture = useFixture("recorded-run");
  const run = fixture.data?.fixture;
  if (!run) {
    return (
      <Panel id="recorded" title="Recorded run" tag={<Tag kind="recorded" />}>
        {fixture.isError ? (
          <ErrorView title="The recorded run" error={fixture.error} />
        ) : (
          <LoadingView label="the recorded run" />
        )}
      </Panel>
    );
  }
  const [from, to] = run.run.measured_window_s;
  return (
    <Panel
      id="recorded"
      title="Recorded run: a healthy run, no fault, no picker"
      tag={<Tag kind="recorded" />}
    >
      <p className="muted">
        Recorded {formatDate(run.run.date)} on {run.run.machine}; run <code>{run.run.run_id}</code>,
        seed {run.run.seed}; {formatInt(run.run.rate_per_s)} requests/s. Measured window [
        {formatInt(from)}, {formatInt(to)}) s of the load generator's clock; client-side latency.{" "}
        {run.run.routing}.
      </p>
      <div className="table-scroll">
        <table>
          <caption className="visually-hidden">Per-class results of the recorded run</caption>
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
                Mean (ms)
              </th>
              <th scope="col" className="num">
                p50 (ms)
              </th>
              <th scope="col" className="num">
                p99 (ms)
              </th>
              <th scope="col" className="num">
                Max (ms)
              </th>
              <th scope="col" className="num">
                Target p99 (ms)
              </th>
            </tr>
          </thead>
          <tbody>
            {run.classes.map((c: RecordedClass) => (
              <tr key={c.name}>
                <th scope="row">{c.name}</th>
                <td className="num">{formatInt(c.window.n)}</td>
                <td className="num">{formatInt(c.window.non2xx)}</td>
                <td className="num">{formatMs(c.window.mean_ms)}</td>
                <td className="num">{formatMs(c.window.p50_ms)}</td>
                <td className="num">{formatMs(c.window.p99_ms)}</td>
                <td className="num">{formatMs(c.window.max_ms)}</td>
                <td className="num">{formatInt(c.slo_ms)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="small faint">
        From <code>console/demo-data/v1/recorded-run.json</code> (the run's own report for its
        measured window). {run.run.checks_passed.passed} of {run.run.checks_passed.of} checks
        passed.
      </p>
    </Panel>
  );
}

interface ConsoleRow {
  run: DemoRun;
  cls: NonNullable<DemoRun["results"]>["classes"][number] | null;
}

function ConsoleSection() {
  const runs = useDemoRuns();
  const list = (runs.data?.runs ?? []).slice(0, LATEST_RUNS);
  const rows: ConsoleRow[] = list.flatMap<ConsoleRow>((run) =>
    run.results?.classes.length
      ? run.results.classes.map((cls) => ({ run, cls }))
      : [{ run, cls: null }],
  );
  const columns: ColumnSpec<ConsoleRow>[] = [
    {
      id: "run",
      header: "Run",
      value: (r) => r.run.run_id,
      render: (r) => <code>{r.run.run_id}</code>,
    },
    {
      id: "started",
      header: "Started (UTC)",
      value: (r) => formatDateTime(r.run.started_at.value),
    },
    {
      id: "status",
      header: "Status",
      value: (r) => (isRunStatus(r.run.status) ? STATUS[r.run.status].word : r.run.status),
    },
    {
      id: "class",
      header: "Class",
      value: (r) => r.cls?.name ?? null,
      reason: () => "no results: the run did not reach its report",
    },
    { id: "n", header: "Requests", numeric: true, value: (r) => r.cls?.requests ?? null },
    {
      id: "p99",
      header: "p99",
      unit: "ms",
      numeric: true,
      value: (r) => r.cls?.p99_ms ?? null,
      render: (r) => formatMs(r.cls?.p99_ms),
    },
    {
      id: "target",
      header: "Target p99",
      unit: "ms",
      numeric: true,
      value: (r) => r.cls?.target_ms ?? null,
    },
    {
      id: "within",
      header: "Within target",
      value: (r) =>
        r.cls?.p99_within_target === null || r.cls === null
          ? null
          : r.cls.p99_within_target
            ? "yes"
            : "no",
    },
  ];
  return (
    <Panel
      id="console-runs"
      title="Testbed runs from this console"
      tag={<Tag kind="testbed" />}
      flush
    >
      <p className="muted panel-body">
        Development machine — functional checks, not measurements. Each row is one class of one run
        started from Testbed run; the newest {formatInt(LATEST_RUNS)} runs are listed.
      </p>
      {runs.isError ? (
        <ErrorView
          title="The console runs"
          error={runs.error}
          onRetry={() => void runs.refetch()}
        />
      ) : !runs.data ? (
        <LoadingView label="the console runs" />
      ) : (
        <DataTable
          caption="Testbed runs from this console, per class"
          columns={columns}
          rows={rows}
          rowId={(r) => `${r.run.run_id}/${r.cls?.name ?? "none"}`}
          empty={{
            sentence:
              "No testbed run has been started from this console on this machine yet. Start one on the Testbed run page.",
          }}
        />
      )}
    </Panel>
  );
}

export function ResultsScreen() {
  return (
    <div className="page">
      <div className="page-head">
        <h1>Results</h1>
        <p className="lead">
          Every result with its kind: simulation results of the frozen simulator, the recorded
          healthy run, and the testbed runs started from this console. They are never mixed in one
          table. Measured fault effects on the testbed are not shown before the pre-registered
          realism study has run.
        </p>
      </div>
      <SimulationSection />
      <RecordedSection />
      <ConsoleSection />
    </div>
  );
}
