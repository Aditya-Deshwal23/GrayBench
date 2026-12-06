// Current run, or an explicit Idle with the last run; then the last run's per-class p99 per 1 s
// bin (loadgen clock), drawn from /v1/runs/{id}/series with a table view. The panel follows the
// live SSE run_state events (the Overview refetches on each), so a new run appears without reload.
import { useMemo } from "react";
import type { Schemas } from "../../api/client";
import { useCurrentRun, useRunSeries } from "../../api/queries";
import { Badge, statusTone } from "../../components/Badge";
import { EvidencePill } from "../../components/EvidencePill";
import { KeyValueList } from "../../components/KeyValueList";
import { LineChart, type ChartSeries } from "../../components/LineChart";
import { Panel } from "../../components/Panel";
import { ProvenanceChip } from "../../components/Provenance";
import { QueryView } from "../../components/QueryView";
import { LoadingView, UnavailableView } from "../../components/StateView";
import { POLL_MS } from "../../lib/constants";
import { shortSha } from "../../lib/hash";
import { formatStamp } from "../../lib/time";
import { formatNumber } from "../../lib/units";
import { yesNo } from "./format";

type CurrentRun = Schemas["CurrentRun"];
type RunMeta = Schemas["RunMeta"];
type Series = Schemas["Series"];

const P99_MAX_NOTE = "p99 = max (n < 100)";

function RunFacts({ run }: { run: RunMeta }) {
  return (
    <KeyValueList
      label={`Run ${run.run_id}`}
      items={[
        { label: "run", value: <code>{run.run_id}</code> },
        {
          label: "experiment · scenario · arm · seed",
          value: `${run.experiment_id} · ${run.scenario ?? "—"} · ${run.arm ?? "—"} · ${run.seed ?? "—"}`,
        },
        {
          label: "status",
          value: run.status ? <Badge tone={statusTone(run.status)} label={run.status} /> : null,
          reason: "run.json has no status",
        },
        {
          label: "start (runner wall)",
          value: run.start ? formatStamp(run.start.value) : null,
          reason: "run.json not present",
        },
        {
          label: "end (runner wall)",
          value: run.end ? formatStamp(run.end.value) : null,
          reason: "not finished or run.json not present",
        },
        {
          label: "commit",
          value: run.git_commit ? <code>{shortSha(run.git_commit)}</code> : null,
          reason: "run.json not present",
        },
        {
          label: "dirty tree at run time",
          value: yesNo(run.dirty),
          reason: "run.json not present",
        },
        { label: "host", value: run.host_label },
      ]}
    />
  );
}

export function seriesToChart(series: Series): ChartSeries[] {
  return series.classes.map((c, index) => ({
    name: c.class_name,
    colour: index + 1,
    reference: c.slo_ms,
    points: c.points.map((p) => ({
      x: p.t_start_s,
      y: p.value_ms,
      n: p.n_2xx,
      note: p.reason ?? (p.p99_equals_max ? P99_MAX_NOTE : null),
    })),
  }));
}

function LastRunChart({ run }: { run: RunMeta }) {
  const query = useRunSeries(run.run_id);
  const chart = useMemo(() => (query.data ? seriesToChart(query.data) : []), [query.data]);
  if (query.isPending) return <LoadingView label="run series" />;
  if (query.isError) return <UnavailableView title="Run series" reason={query.error.message} />;
  const series = query.data;
  if (series.availability !== "available") {
    return (
      <UnavailableView
        title="Run series not available on this machine"
        reason={series.reason ?? "no reason given"}
      />
    );
  }
  const window = series.measured_window;
  return (
    <div>
      <h3>
        p99 per class, {series.bin_s} s bins — run <code>{run.run_id}</code>
      </h3>
      <LineChart
        title={`p99 per class, run ${run.run_id}`}
        series={chart}
        xLabel="t (s, loadgen clock)"
        yLabel="p99 (ms)"
        referenceLabel="class SLO (ms)"
      />
      <p className="small faint">
        Bins by send time on the loadgen clock (nearest rank, as collect.py).{" "}
        {window
          ? `Measured window [${formatNumber(window.start_s)} s, ${formatNumber(window.end_s)} s); the rest is warm-up. `
          : ""}
        {(series.faults?.scheduled ?? [])
          .map(
            (f) =>
              `${f.fault} pod #${f.pod_index ?? "—"} scheduled [${formatNumber(f.window_start_s)} s, ${formatNumber(f.window_end_s)} s) in scenario seconds`,
          )
          .join("; ")}
        {series.faults?.scheduled.length ? " — not converted to the loadgen clock." : ""}
      </p>
    </div>
  );
}

function Body({ data }: { data: CurrentRun }) {
  const run = data.state === "running" ? data.run : data.last_run;
  return (
    <div className="state" style={{ padding: 0 }}>
      {data.state === "running" && data.run ? (
        <>
          <div className="state-title">
            <Badge tone="neutral" label="running" />
            <h3>{data.run.run_id}</h3>
            <EvidencePill info={data.run.evidence} />
          </div>
          <KeyValueList
            items={[
              {
                label: "elapsed / planned (s)",
                value:
                  data.t_elapsed_s === null
                    ? null
                    : `${formatNumber(data.t_elapsed_s)} / ${formatNumber(data.t_planned_s)}`,
                reason: data.t_elapsed_reason,
              },
              { label: "elapsed note", value: data.t_elapsed_note },
              {
                label: "faults",
                value:
                  data.faults
                    .map((f) => `${f.fault} [${f.window_start_s}, ${f.window_end_s}) s scheduled`)
                    .join("; ") || null,
                reason: "no faults in this scenario",
              },
            ]}
          />
          <RunFacts run={data.run} />
        </>
      ) : (
        <>
          <div className="state-title">
            <Badge tone="neutral" label="Idle" />
            <h3>
              {data.last_run
                ? `last run ${data.last_run.run_id}`
                : "no run recorded on this machine"}
            </h3>
            {data.last_run ? <EvidencePill info={data.last_run.evidence} /> : null}
          </div>
          {data.reason ? <p className="muted">{data.reason}</p> : null}
          {data.last_run ? <RunFacts run={data.last_run} /> : null}
        </>
      )}
      {run ? <LastRunChart run={run} /> : null}
    </div>
  );
}

export function CurrentRunPanel() {
  const query = useCurrentRun();
  const data = query.data;
  return (
    <Panel
      title="Current run"
      id="current-run"
      pill={data?.last_run ? <EvidencePill info={data.last_run.evidence} /> : null}
      provenance={
        data ? (
          <ProvenanceChip
            source="run.json"
            run={data.run?.run_id ?? data.last_run?.run_id ?? null}
            generatedAt={data.generated_at}
            periodMs={POLL_MS.currentRun}
            sources={data.sources}
            title="Current run"
          />
        ) : null
      }
    >
      <QueryView query={query} label="current run">
        {(d) => <Body data={d} />}
      </QueryView>
    </Panel>
  );
}
