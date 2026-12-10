// The detail column: the selected request (from requests.jsonl.gz of the recorded run) and the
// requests sent just before the replay position, as buttons (the keyboard path to every dot).
import type { CSSProperties } from "react";
import { PERCENT } from "../../lib/constants";
import { formatMs, formatNumber, shortPod } from "../../lib/format";
import { recent, request, type ReplayIndex } from "../../lib/replay";

const cls = (i: number) => ({ "--c": `var(--series-${i + 1})` }) as CSSProperties;

export function RequestDetail({
  ix,
  t,
  selected,
  onSelect,
  count,
}: {
  ix: ReplayIndex;
  t: number;
  selected: number;
  onSelect: (i: number) => void;
  count: number;
}) {
  const r = selected >= 0 ? request(ix, selected) : null;
  const ids = recent(ix, Math.floor(t * count) / count, count);
  const ratio = r && r.latencyMs !== null ? r.latencyMs / r.sloMs : null;
  return (
    <aside className="detail" aria-labelledby="req-title">
      <h2 id="req-title">Selected request</h2>
      {r ? (
        <>
          <div className="verdict">
            <strong className="num">
              {r.latencyMs === null ? "no answer" : `${formatMs(r.latencyMs)} ms`}
            </strong>
            {ratio !== null ? (
              <span>
                {ratio <= 1 ? "within" : "over"} the {r.className} target of {formatNumber(r.sloMs)}{" "}
                ms ({formatNumber(ratio * PERCENT, 0)} % of it)
              </span>
            ) : null}
          </div>
          <dl className="kv">
            <dt>Request</dt>
            <dd className="num">{r.lid}</dd>
            <dt>Class</dt>
            <dd>
              <span className="cls" style={cls(r.classIndex)}>
                {r.className}
              </span>
            </dd>
            <dt>Sent at</dt>
            <dd className="num">{r.sentS.toFixed(1)} s into the run</dd>
            <dt>Answered at</dt>
            <dd className="num">{r.doneS === null ? "—" : `${r.doneS.toFixed(1)} s`}</dd>
            <dt>Gateway</dt>
            <dd>
              {r.gatewayId} <span className="faint">({shortPod(r.gatewayPod)})</span>
            </dd>
            <dt>Pod</dt>
            <dd>
              {r.podName ? (
                <>
                  {r.podName} <span className="faint">on {r.podNode}</span>
                </>
              ) : (
                "— (no pod echo)"
              )}
            </dd>
            <dt>Status</dt>
            <dd className="num">{r.status === 0 ? "no response" : `HTTP ${r.status}`}</dd>
            <dt>Source</dt>
            <dd className="faint">requests.jsonl.gz (load generator), run {ix.run.run.run_id}</dd>
          </dl>
        </>
      ) : (
        <p className="muted">Pick a request below or click a dot on the map.</p>
      )}
      <h2 id="recent-title">Sent just before this moment</h2>
      <ul className="recent" aria-labelledby="recent-title">
        {ids.map((i) => {
          const q = request(ix, i);
          return (
            <li key={i}>
              <button
                type="button"
                aria-current={i === selected ? "true" : undefined}
                onClick={() => onSelect(i)}
              >
                <span className="visually-hidden">Request {q.lid}, sent at </span>
                <span className="num">{q.sentS.toFixed(1)} s</span>
                <span className="cls" style={cls(q.classIndex)}>
                  {q.className}
                </span>
                <span className="num">{formatMs(q.latencyMs)} ms</span>
              </button>
            </li>
          );
        })}
      </ul>
      <p className="hint">
        <kbd>Space</kbd> play or pause, <kbd>←</kbd> <kbd>→</kbd> one second (with <kbd>Shift</kbd>{" "}
        ten), <kbd>[</kbd> <kbd>]</kbd> speed, <kbd>J</kbd> <kbd>K</kbd> next or previous request.
      </p>
    </aside>
  );
}
