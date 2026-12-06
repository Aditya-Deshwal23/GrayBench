// <dl> of label / value; units go in labels; an unknown value is "—" with its reason (never 0).
import type { ReactNode } from "react";
import { Tooltip } from "./Tooltip";

export interface KV {
  label: string;
  value: ReactNode | null | undefined;
  reason?: string | null;
}

export function Unknown({ reason }: { reason?: string | null }) {
  if (!reason) return <span aria-label="unknown">—</span>;
  return (
    <Tooltip content={reason}>
      <button type="button" className="btn btn-quiet" aria-label={`unknown: ${reason}`}>
        —
      </button>
    </Tooltip>
  );
}

export function KeyValueList({ items, label }: { items: readonly KV[]; label?: string }) {
  return (
    <dl className="kv" aria-label={label}>
      {items.map((item) => (
        <div key={item.label} style={{ display: "contents" }}>
          <dt>{item.label}</dt>
          <dd>
            {item.value === null || item.value === undefined || item.value === "" ? (
              <Unknown reason={item.reason ?? null} />
            ) : (
              item.value
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}
