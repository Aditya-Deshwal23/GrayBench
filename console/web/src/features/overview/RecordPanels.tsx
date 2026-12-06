// Milestones, last 5 runs (failed included, dirty-tree flag), Gate A, repository, hosts and the
// evidence summary — all from GET /v1/overview, each value with its unit, source and age.
import { useMemo } from "react";
import type { Schemas } from "../../api/client";
import { Badge, statusTone } from "../../components/Badge";
import { DataTable, type ColumnSpec } from "../../components/DataTable";
import { EvidencePill, RECORD } from "../../components/EvidencePill";
import { useInspector } from "../../components/Inspector";
import { KeyValueList } from "../../components/KeyValueList";
import { Panel } from "../../components/Panel";
import { ProvenanceChip } from "../../components/Provenance";
import { POLL_MS } from "../../lib/constants";
import { shortSha } from "../../lib/hash";
import { formatStamp } from "../../lib/time";
import { formatBytesGiB } from "../../lib/units";
import { lineRef, yesNo } from "./format";

type Overview = Schemas["Overview"];
type Milestone = Schemas["Milestone"];
type RunAttempt = Schemas["RunAttempt"];
type Host = Schemas["Host"];
type EvidenceCount = Schemas["EvidenceCount"];

function Prov({ data, source, title }: { data: Overview; source: string; title: string }) {
  return (
    <ProvenanceChip
      source={source}
      generatedAt={data.generated_at}
      periodMs={POLL_MS.overview}
      sources={data.sources}
      title={title}
    />
  );
}

export function MilestonesPanel({ data }: { data: Overview }) {
  const inspector = useInspector();
  const columns = useMemo<ColumnSpec<Milestone>[]>(
    () => [
      { id: "id", header: "task", value: (m) => m.id, render: (m) => <code>{m.id}</code> },
      {
        id: "title",
        header: "title",
        value: (m) => m.title,
        wrap: true,
        reason: () => "Status-log task without a §2 title",
      },
      {
        id: "status",
        header: "status",
        value: (m) => m.status,
        render: (m) => <Badge tone={statusTone(m.status)} label={m.status} />,
      },
      {
        id: "levels",
        header: "evidence levels",
        value: (m) => m.evidence_levels.join(" + ") || null,
        reason: () => "no level named in the record",
      },
      { id: "date", header: "date", value: (m) => m.date, reason: () => "no date in the record" },
      {
        id: "origin",
        header: "row",
        value: (m) => (m.origin === "status_log" ? "Status log" : "§2"),
        render: (m) => <code>{lineRef(m.source)}</code>,
      },
    ],
    [],
  );
  return (
    <Panel
      title="Milestones"
      id="milestones"
      pill={<EvidencePill info={RECORD} />}
      provenance={<Prov data={data} source="progress-tracker.md" title="Milestones" />}
    >
      <p className="small faint">
        Newest Status-log row per task (D-029), else the tracker §2 cell; verbatim.
      </p>
      <DataTable
        caption="Milestones"
        columns={columns}
        rows={data.milestones}
        rowId={(m) => m.id}
        onOpen={(m) =>
          inspector.show({
            title: `${m.id} — ${m.status}`,
            subtitle: m.title ?? undefined,
            items: [
              { label: "evidence (verbatim)", value: m.evidence, reason: "empty in the record" },
              { label: "date", value: m.date, reason: "no date in the record" },
              { label: "commit", value: m.commit, reason: "no commit in the record" },
              { label: "source", value: <code>{lineRef(m.source)}</code> },
            ],
          })
        }
        empty={{ sentence: "The tracker could not be read." }}
      />
    </Panel>
  );
}

export function LatestRunsPanel({ data }: { data: Overview }) {
  const inspector = useInspector();
  const columns = useMemo<ColumnSpec<RunAttempt>[]>(
    () => [
      { id: "run", header: "run", value: (r) => r.run_id, render: (r) => <code>{r.run_id}</code> },
      {
        id: "scenario",
        header: "scenario · arm · seed",
        value: (r) => `${r.scenario} · ${r.arm} · ${r.seed}`,
      },
      {
        id: "status",
        header: "status",
        value: (r) => r.status,
        render: (r) => <Badge tone={statusTone(r.status)} label={r.status} />,
      },
      {
        id: "start",
        header: "start (runner wall)",
        value: (r) => (r.start ? formatStamp(r.start.value) : null),
        reason: (r) => r.run_json_reason,
      },
      {
        id: "dirty",
        header: "dirty tree",
        value: (r) => yesNo(r.dirty),
        reason: (r) => r.run_json_reason ?? "run.json has no dirty flag",
      },
      {
        id: "evidence",
        header: "evidence",
        value: (r) => r.evidence.label,
        render: (r) => <EvidencePill info={r.evidence} />,
      },
    ],
    [],
  );
  return (
    <Panel
      title="Last 5 runs (failed included)"
      id="latest-runs"
      provenance={<Prov data={data} source="raw/state.jsonl" title="Last 5 runs" />}
    >
      {data.latest_runs_reason ? <p className="small muted">{data.latest_runs_reason}</p> : null}
      <DataTable
        caption="Last 5 run attempts"
        columns={columns}
        rows={data.latest_runs}
        rowId={(r) => r.run_id}
        onOpen={(r) =>
          inspector.show({
            title: r.run_id,
            copy: r.run_id,
            items: [
              { label: "experiment", value: r.experiment_id },
              { label: "status", value: r.status },
              { label: "failure reason", value: r.failure_reason, reason: "none recorded" },
              {
                label: "start (runner wall)",
                value: r.start?.value ?? null,
                reason: r.run_json_reason,
              },
              {
                label: "end (runner wall)",
                value: r.end?.value ?? null,
                reason: r.run_json_reason,
              },
              {
                label: "commit",
                value: r.git_commit ? shortSha(r.git_commit) : null,
                reason: r.run_json_reason,
              },
              { label: "dirty tree", value: yesNo(r.dirty), reason: r.run_json_reason },
              { label: "host", value: r.host_label, reason: r.run_json_reason },
              { label: "state row", value: <code>{lineRef(r.state_line)}</code> },
              { label: "evidence", value: r.evidence.tooltip },
            ],
          })
        }
        empty={{
          sentence: "No run attempts are recorded on this machine (raw run data is git-ignored).",
          command: "graybench run experiments/smoke",
        }}
      />
    </Panel>
  );
}

export function GateAPanel({ data }: { data: Overview }) {
  const g = data.gate_a;
  return (
    <Panel
      title="Gate A interviews"
      id="gate-a"
      pill={<EvidencePill info={g.evidence} />}
      provenance={<Prov data={data} source="tally.py" title="Gate A" />}
    >
      <KeyValueList
        items={[
          { label: "interviews coded (count)", value: `${g.complete_in_persona} of ${g.required}` },
          {
            label: "pass rule",
            value: `≥ ${g.pass_threshold} of ${g.required} recognise the problem (tracker §6)`,
          },
          { label: "recognising the problem (count)", value: String(g.passes) },
          { label: "verdict (tally.py)", value: g.verdict },
          { label: "note files (count)", value: String(g.note_files) },
          { label: "notes folder", value: <code>{g.notes_dir}</code> },
          {
            label: "tally errors",
            value: Object.keys(g.errors).length
              ? Object.entries(g.errors)
                  .map(([k, v]) => `${k}: ${v}`)
                  .join("; ")
              : "none",
          },
          { label: "source", value: <code>{lineRef(g.source)}</code> },
        ]}
      />
    </Panel>
  );
}

export function RepositoryPanel({ data }: { data: Overview }) {
  const r = data.repo;
  return (
    <Panel
      title="Repository"
      id="repository"
      pill={<EvidencePill info={RECORD} />}
      provenance={<Prov data={data} source="git (read-only)" title="Repository" />}
    >
      <KeyValueList
        items={[
          { label: "branch", value: r.branch, reason: r.reason },
          {
            label: "HEAD",
            value: r.head ? (
              <span>
                <code>{r.head.sha_short}</code> {r.head.subject}
              </span>
            ) : null,
            reason: r.reason,
          },
          {
            label: "committed (git committer clock)",
            value: r.head?.committed_at ? formatStamp(r.head.committed_at.value) : null,
            reason: r.reason,
          },
          {
            label: "working tree",
            value:
              r.dirty === null ? null : r.dirty ? `dirty (${r.dirty_paths ?? "—"} paths)` : "clean",
            reason: r.reason,
          },
          {
            label: "origin/main",
            value: r.origin_main ? (
              <span>
                <code>{r.origin_main.sha_short}</code> as of {r.origin_main.as_of}
              </span>
            ) : null,
            reason: r.reason ?? "no origin/main ref",
          },
          {
            label: "last fetch (file mtime)",
            value: r.origin_main?.fetched_at ? formatStamp(r.origin_main.fetched_at.value) : null,
            reason: "FETCH_HEAD not found",
          },
          {
            label: "ahead / behind origin/main (commits)",
            value:
              r.origin_main && r.origin_main.ahead !== null
                ? `${r.origin_main.ahead} / ${r.origin_main.behind ?? "—"}`
                : null,
            reason: "not computed",
          },
        ]}
      />
    </Panel>
  );
}

export function HostsPanel({ data }: { data: Overview }) {
  const inspector = useInspector();
  const columns = useMemo<ColumnSpec<Host>[]>(
    () => [
      { id: "role", header: "role", value: (h) => h.role },
      { id: "declared", header: "declared", value: (h) => yesNo(h.declared) },
      { id: "label", header: "label", value: (h) => h.label, reason: (h) => h.reason },
      {
        id: "record",
        header: "record",
        value: (h) => h.record?.record ?? null,
        reason: (h) => h.reason,
      },
      {
        id: "cpus",
        header: "CPUs (observed, run.json)",
        numeric: true,
        value: (h) => h.observed?.cpu_count ?? null,
        reason: () => "no run.json host block",
      },
      {
        id: "docker",
        header: "Docker CPUs",
        numeric: true,
        value: (h) => h.observed?.docker_cpus ?? null,
        reason: () => "no run.json host block",
      },
      {
        id: "mem",
        header: "Docker memory",
        unit: "GiB",
        numeric: true,
        value: (h) =>
          h.observed?.docker_memory_bytes ? formatBytesGiB(h.observed.docker_memory_bytes) : null,
        reason: () => "no run.json host block",
      },
    ],
    [],
  );
  return (
    <Panel
      title="Hosts"
      id="hosts"
      pill={<EvidencePill info={RECORD} />}
      provenance={<Prov data={data} source="D-042" title="Hosts" />}
    >
      <DataTable
        caption="Hosts (D-042)"
        columns={columns}
        rows={data.hosts}
        rowId={(h) => h.role}
        onOpen={(h) =>
          inspector.show({
            title: `${h.role} host`,
            items: [
              { label: "declared", value: yesNo(h.declared) },
              { label: "reason", value: h.reason, reason: "—" },
              { label: "related records", value: h.related_records.join(", ") || "none" },
              {
                label: "record source",
                value: h.record ? <code>{lineRef(h.record.source)}</code> : null,
                reason: "no record",
              },
            ],
            body: h.record ? <blockquote className="quote">{h.record.quote}</blockquote> : null,
          })
        }
        empty={{ sentence: "No host records." }}
      />
    </Panel>
  );
}

export function EvidencePanel({ data }: { data: Overview }) {
  const columns = useMemo<ColumnSpec<EvidenceCount>[]>(
    () => [
      {
        id: "level",
        header: "level",
        value: (e) => e.level,
        render: (e) => <EvidencePill info={{ level: e.level, label: e.label, tooltip: e.level }} />,
      },
      { id: "m", header: "milestones", unit: "count", numeric: true, value: (e) => e.milestones },
      { id: "x", header: "experiments", unit: "count", numeric: true, value: (e) => e.experiments },
    ],
    [],
  );
  return (
    <Panel
      title="Evidence summary"
      id="evidence"
      pill={<EvidencePill info={RECORD} />}
      provenance={<Prov data={data} source="tracker + experiments" title="Evidence summary" />}
    >
      <p className="small faint">
        Milestones and experiments naming each evidence level (brief §F5); a milestone may name
        several.
      </p>
      <DataTable
        caption="Evidence levels"
        columns={columns}
        rows={data.evidence_counts}
        rowId={(e) => e.level}
        empty={{ sentence: "No evidence levels recorded." }}
      />
    </Panel>
  );
}
