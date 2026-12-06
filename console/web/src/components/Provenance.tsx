// ProvenanceChip: "source · run · age"; Enter/click opens the Inspector with every source's path,
// SHA-256 or commit, evidence level and observed_at, plus the response's generated_at.
import { FileIcon } from "@primer/octicons-react";
import type { Schemas } from "../api/client";
import { ageSeconds, formatAge, formatStamp } from "../lib/time";
import { useNow } from "../lib/useNow";
import { isStale } from "./FreshnessIndicator";
import { useInspector } from "./Inspector";

type Source = Schemas["Source"];
type Stamp = Schemas["TimeStamp"];

const TICK_MS = 1000;

export function SourcesList({ sources }: { sources: readonly Source[] }) {
  if (!sources.length) return <p className="muted small">No sources listed.</p>;
  return (
    <ul className="chain" aria-label="Sources">
      {sources.map((s) => (
        <li
          key={`${s.kind}:${s.path}`}
          style={{ flexDirection: "column", alignItems: "flex-start" }}
        >
          <code>{s.path}</code>
          <span className="faint">
            {s.kind}
            {s.evidence ? ` · ${s.evidence}` : ""}
            {s.sha256 ? ` · sha256 ${s.sha256.slice(0, 16)}…` : ""}
            {s.commit ? ` · commit ${s.commit.slice(0, 7)}` : ""}
            {` · observed ${formatStamp(s.observed_at.value)} (${s.observed_at.clock})`}
          </span>
          {s.note ? <span className="faint">{s.note}</span> : null}
        </li>
      ))}
    </ul>
  );
}

export function ProvenanceChip({
  source,
  run,
  generatedAt,
  periodMs,
  sources,
  title,
}: {
  source: string;
  run?: string | null;
  generatedAt: Stamp | null | undefined;
  periodMs: number;
  sources: readonly Source[];
  title: string;
}) {
  const now = useNow(TICK_MS);
  const inspector = useInspector();
  const age = ageSeconds(generatedAt?.value, now);
  const stale = isStale(age, periodMs);
  const ageText = stale ? `stale, ${formatAge(age).replace(" ago", " old")}` : formatAge(age);
  const text = [source, run, ageText].filter(Boolean).join(" · ");
  return (
    <button
      type="button"
      className="prov"
      data-stale={stale}
      aria-label={`Provenance of ${title}: ${text}`}
      onClick={() =>
        inspector.show({
          title: `Provenance — ${title}`,
          items: [
            {
              label: "generated_at",
              value: generatedAt ? `${generatedAt.value} (${generatedAt.clock})` : null,
              reason: "no response yet",
            },
            { label: "age", value: ageText },
            { label: "update period (s)", value: String(periodMs / TICK_MS) },
          ],
          body: <SourcesList sources={sources} />,
        })
      }
    >
      <FileIcon size={16} aria-hidden="true" />
      <span>{text}</span>
    </button>
  );
}
