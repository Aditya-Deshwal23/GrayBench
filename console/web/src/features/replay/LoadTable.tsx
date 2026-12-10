// Load per pod in the replay's current second: CPU against the pod's limit (1 s cgroup samples)
// and requests in flight at the replay position. Postgres in-flight work is not recorded.
import type { CSSProperties } from "react";
import type { RecordedRun } from "../../lib/fixtures";
import { LOAD_TABLE_COLUMNS, MILLI, PERCENT } from "../../lib/constants";
import { formatInt, formatMillicores, shortPod } from "../../lib/format";

function Row({
  name,
  label,
  node,
  limit,
  inflight,
  cores,
}: {
  name: string;
  label: string;
  node: string;
  limit: number;
  inflight: string;
  cores: number | null;
}) {
  const share = cores === null ? 0 : Math.min(1, (cores * MILLI) / limit);
  return (
    <tr>
      <th scope="row" title={`${name} on ${node}`}>
        {label}
      </th>
      <td
        className="num bar"
        style={{ "--share": `${(share * PERCENT).toFixed(1)}%` } as CSSProperties}
      >
        {formatMillicores(cores)}
        <span className="lim"> / {formatInt(limit)}</span>
      </td>
      <td className="num">{inflight}</td>
    </tr>
  );
}

export function LoadTable({
  run,
  second,
  perPod,
  perGateway,
}: {
  run: RecordedRun;
  second: number;
  perPod: readonly number[];
  perGateway: readonly number[];
}) {
  const cpu = (name: string) => run.per_second.pod_cpu_cores[name]?.[second] ?? null;
  return (
    <>
      <table className="load-table">
        <caption className="visually-hidden">
          Load per pod in second {second} of the recorded run
        </caption>
        <thead>
          <tr>
            <th scope="col">Pod</th>
            <th scope="col" className="num">
              CPU (millicores of limit)
            </th>
            <th scope="col" className="num">
              In flight
            </th>
          </tr>
        </thead>
        <tbody>
          <tr className="group">
            <td colSpan={LOAD_TABLE_COLUMNS}>Service pods</td>
          </tr>
          {run.pods.map((p, i) => (
            <Row
              key={p.uid}
              name={p.name}
              label={shortPod(p.name)}
              node={p.node}
              limit={p.cpu_limit_m}
              inflight={String(perPod[i] ?? 0)}
              cores={cpu(p.name)}
            />
          ))}
          <tr className="group">
            <td colSpan={LOAD_TABLE_COLUMNS}>Gateways and database</td>
          </tr>
          {run.gateways.map((g, i) => (
            <Row
              key={g.id}
              name={g.pod}
              label={`Gateway ${g.id}`}
              node={g.node}
              limit={g.cpu_limit_m}
              inflight={String(perGateway[i] ?? 0)}
              cores={cpu(g.pod)}
            />
          ))}
          {run.other_pods.map((o) => (
            <Row
              key={o.name}
              name={o.name}
              label="Postgres"
              node={o.node}
              limit={o.cpu_limit_m}
              inflight="—"
              cores={cpu(o.name)}
            />
          ))}
        </tbody>
      </table>
      <p className="caption small panel-body">
        Second {second} of {run.run.duration_s}. CPU is the pod's cgroup use over that second
        against its limit; in flight counts requests sent but not yet answered at the replay
        position. Postgres in-flight work is not recorded per request.
      </p>
    </>
  );
}
