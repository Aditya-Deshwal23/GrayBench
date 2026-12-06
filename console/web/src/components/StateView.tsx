// The StateView family (ui-context §6 + Amendment UI-A1): loading, empty, stale, partial, error,
// disconnected, sealed, planned. Each has a heading-like title and plain-language text.
import { AlertIcon, LockIcon, PlugIcon, XCircleIcon } from "@primer/octicons-react";
import { useEffect, useState, type ReactNode } from "react";
import type { Schemas } from "../api/client";
import type { ApiError } from "../api/client";
import { LAYOUT, LOADING_DELAY_MS } from "../lib/constants";
import { formatAge } from "../lib/time";
import { Badge, statusTone } from "./Badge";
import { CopyCommand } from "./CopyCommand";
import { InlineCode } from "./InlineCode";
import { Tooltip } from "./Tooltip";

type ChainItem = Schemas["ChainItem"];

/** Skeleton rows of the final height, shown only after 300 ms in flight (no layout shift). */
export function LoadingView({
  rows = LAYOUT.skeletonRows,
  label,
}: {
  rows?: number;
  label: string;
}) {
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const id = setTimeout(() => setVisible(true), LOADING_DELAY_MS);
    return () => clearTimeout(id);
  }, []);
  return (
    <div className="state" role="status" aria-busy="true" aria-label={`Loading ${label}`}>
      {Array.from({ length: rows }, (_, i) => (
        <div
          key={i}
          className="skeleton-row"
          style={{ visibility: visible ? "visible" : "hidden" }}
        />
      ))}
    </div>
  );
}

export function EmptyView({
  title,
  sentence,
  command,
}: {
  title: string;
  sentence: string;
  command?: string;
}) {
  return (
    <div className="state" role="status">
      <div className="state-title">
        <h3>{title}</h3>
      </div>
      <p className="muted">{sentence}</p>
      {command ? <CopyCommand command={command} /> : null}
    </div>
  );
}

/** A source exists but is not readable right now (e.g. the cluster is down): the API's reason. */
export function UnavailableView({
  title,
  reason,
  command,
}: {
  title: string;
  reason: string;
  command?: string;
}) {
  return (
    <div className="state" role="status">
      <div className="state-title">
        <Badge tone="warn" label="unavailable" />
        <h3>{title}</h3>
      </div>
      <p className="muted">{reason}</p>
      {command ? <CopyCommand command={command} /> : null}
    </div>
  );
}

export function StaleNote({ ageSeconds }: { ageSeconds: number | null }) {
  return (
    <span className="badge" data-tone="warn" role="status">
      <AlertIcon size={16} aria-hidden="true" />
      <span>{`stale, ${formatAge(ageSeconds).replace(" ago", " old")}`}</span>
    </span>
  );
}

/** Partial: rows shown; a missing value is "—" with the reason in a tooltip. */
export function PartialNote({ missing }: { missing: readonly { what: string; reason: string }[] }) {
  if (!missing.length) return null;
  return (
    <div className="state small" role="status">
      <div className="state-title">
        <Badge tone="warn" label="partial" />
        <span className="muted">Some sources are missing; affected cells show —.</span>
      </div>
      <ul className="chain">
        {missing.map((m) => (
          <li key={m.what}>
            <strong>{m.what}</strong>
            <span className="muted">{m.reason}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function ErrorView({
  title,
  error,
  onRetry,
}: {
  title: string;
  error: Error;
  onRetry: () => void;
}) {
  const apiError = error as Partial<ApiError>;
  return (
    <div className="state" role="alert">
      <div className="state-title">
        <XCircleIcon size={16} aria-hidden="true" />
        <h3>{`${title}: the request failed`}</h3>
      </div>
      <p className="muted">{error.message}</p>
      <p className="small faint">
        Request id: <code>{apiError.requestId ?? "— (no response from the API)"}</code>
      </p>
      <div>
        <button type="button" className="btn" onClick={onRetry}>
          Retry
        </button>
      </div>
    </div>
  );
}

/** SSE closed: a banner under the top bar (never covering content); the last data stays, stale. */
export function DisconnectedBanner({
  retryInMs,
  lastEventAge,
}: {
  retryInMs: number | null;
  lastEventAge: number | null;
}) {
  const retry =
    retryInMs === null
      ? "the browser is reconnecting"
      : `retrying in ${Math.ceil(retryInMs / 1000)} s`;
  return (
    <div className="banner" data-tone="warn" role="status">
      <span className="badge" data-tone="warn">
        <PlugIcon size={16} aria-hidden="true" />
        <span>Disconnected</span>
      </span>
      <span>
        Live run stream closed — {retry}. Last event {formatAge(lastEventAge)}; values shown are the
        last received and may be stale.
      </span>
    </div>
  );
}

export function SealedView({
  total,
  remaining,
  reason,
}: {
  total: number | null;
  remaining: number | null;
  reason: string;
}) {
  const count =
    total !== null && remaining !== null
      ? `${remaining} of ${total} runs remaining`
      : `runs remaining: unknown — ${reason}`;
  return (
    <div className="sealed-hatch">
      <svg aria-hidden="true">
        <defs>
          <pattern
            id="hatch"
            width="8"
            height="8"
            patternUnits="userSpaceOnUse"
            patternTransform="rotate(45)"
          >
            <line x1="0" y1="0" x2="0" y2="8" stroke="currentColor" strokeWidth="2" />
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill="url(#hatch)" />
      </svg>
      <div className="state" role="status">
        <div className="state-title">
          <LockIcon size={16} aria-hidden="true" />
          <h3>Results are sealed until the run set is complete</h3>
        </div>
        <p>{count}</p>
      </div>
    </div>
  );
}

export function ChainList({ chain }: { chain: readonly ChainItem[] }) {
  return (
    <ol className="chain" aria-label="Prerequisite chain">
      {chain.map((item) => (
        <li key={item.id}>
          <code>{item.id}</code>
          <Badge tone={statusTone(item.status)} label={item.status ?? "unknown"} />
          <span className="muted">
            <InlineCode text={item.title ?? item.note ?? ""} />
          </span>
          {item.note && item.title ? <span className="faint">({item.note})</span> : null}
        </li>
      ))}
    </ol>
  );
}

/**
 * Planned (D-045 (2)): title, what will appear, the building milestone and its prerequisite chain
 * with statuses from the API; controls shown disabled with a tooltip naming the milestone. No
 * numbers, no sample rows, no skeletons.
 */
export function PlannedView({
  title,
  willShow,
  building,
  chain,
  task,
  controls,
  headingLevel = 2,
}: {
  title: string;
  willShow: ReactNode;
  building: ChainItem;
  chain: readonly ChainItem[];
  task?: string;
  controls?: ReactNode;
  headingLevel?: 2 | 3;
}) {
  const Heading = headingLevel === 2 ? "h2" : "h3";
  return (
    <section className="state" aria-label={`${title} (planned)`}>
      <div className="state-title">
        <Heading>{title}</Heading>
        <Badge tone="planned" label={`planned (${building.id})`} />
      </div>
      <p>{typeof willShow === "string" ? <InlineCode text={willShow} /> : willShow}</p>
      <p className="small">
        Built by <code>{building.id}</code>
        {building.title ? (
          <>
            {" “"}
            <InlineCode text={building.title} />”
          </>
        ) : null}{" "}
        — status <Badge tone={statusTone(building.status)} label={building.status ?? "unknown"} />
        {task ? <span className="muted">{` · console task ${task}`}</span> : null}
      </p>
      {controls ? <div className="planned-controls">{controls}</div> : null}
      <details open>
        <summary className="small">
          Prerequisite chain ({chain.length}, statuses from the tracker)
        </summary>
        <ChainList chain={chain} />
      </details>
    </section>
  );
}

/** A control rendered disabled in the planned state: aria-disabled + a tooltip naming the milestone. */
export function DisabledControl({ label, milestone }: { label: string; milestone: string }) {
  return (
    <Tooltip content={`Arrives with ${milestone}`}>
      <button
        type="button"
        className="btn"
        aria-disabled="true"
        onClick={(e) => e.preventDefault()}
      >
        {label}
      </button>
    </Tooltip>
  );
}
