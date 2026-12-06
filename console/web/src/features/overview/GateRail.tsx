// Gate rail (brief §G1 order): a checks list — status icon + word, gate id, short reason, Record
// pill, and expandable evidence: timing, pass rule and consequence quoted verbatim with line
// references; a blocked gate shows the quoted blocking record. ↑ ↓ move; Enter expands.
import { useRef, useState, type KeyboardEvent } from "react";
import type { Schemas } from "../../api/client";
import { Badge, statusTone } from "../../components/Badge";
import { EvidencePill, RECORD } from "../../components/EvidencePill";
import { lineRef } from "./format";

type Gate = Schemas["Gate"];
type GateQuote = Schemas["GateQuote"];

const STATUS_WORD: Record<Gate["status"], string> = {
  pending: "pending",
  in_progress: "in progress",
  blocked: "blocked",
  decided: "decided",
};

function Quotes({ title, quotes }: { title: string; quotes: readonly GateQuote[] }) {
  return (
    <div>
      <h3>{title}</h3>
      <ul className="chain">
        {quotes.map((q) => (
          <li
            key={`${q.role}:${q.record}:${q.source.path}:${q.source.line ?? ""}`}
            style={{ flexDirection: "column", alignItems: "flex-start" }}
          >
            <blockquote className="quote">{q.quote ?? "— (not found in the record)"}</blockquote>
            <span className="faint">
              {q.role === "fails_when" ? "fails when · " : ""}
              {q.record} · {q.authority} · <code>{lineRef(q.source)}</code>
            </span>
            {q.note ? <span className="faint">{q.note}</span> : null}
          </li>
        ))}
      </ul>
    </div>
  );
}

function GateEvidence({ gate }: { gate: Gate }) {
  return (
    <div className="gate-evidence" id={`gate-${gate.id}-evidence`}>
      {gate.blocked_by.map((b) => (
        <div key={b.record}>
          <h3>Blocked by {b.record}</h3>
          <blockquote className="quote">{b.quote}</blockquote>
          <span className="faint">
            <code>{lineRef(b.source)}</code>
          </span>
        </div>
      ))}
      <Quotes title="Timing" quotes={gate.timing} />
      <Quotes title="Pass rule" quotes={gate.pass_rule} />
      <Quotes title="Consequence" quotes={gate.consequence} />
      {gate.tests.length ? (
        <div>
          <h3>Prerequisite tests (tracker Appendix AT)</h3>
          <ul className="chain">
            {gate.tests.map((t) => (
              <li key={t.id}>
                <code>{t.id}</code>
                <span>{t.status ?? "— (row not found)"}</span>
                <span className="faint">{lineRef(t.source)}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <div>
        <h3>Mapped milestones</h3>
        <ul className="chain">
          {gate.milestones.map((m) => (
            <li key={m.id}>
              <code>{m.id}</code>
              <Badge tone={statusTone(m.status)} label={m.status ?? "unknown"} />
              <span className="faint">{lineRef(m.source)}</span>
            </li>
          ))}
        </ul>
        <p className="faint">
          {gate.mapping} — status rule: {gate.status_reason}
        </p>
      </div>
    </div>
  );
}

export function GateRail({ gates }: { gates: readonly Gate[] }) {
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const refs = useRef<(HTMLButtonElement | null)[]>([]);

  const onKey = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    const step = event.key === "ArrowDown" ? 1 : event.key === "ArrowUp" ? -1 : 0;
    if (step) {
      event.preventDefault();
      refs.current[index + step]?.focus();
    }
  };

  return (
    <ul className="gate-rail" aria-label="Gates (brief §G1 order)">
      {gates.map((gate, index) => {
        const expanded = Boolean(open[gate.id]);
        return (
          <li key={gate.id} className="gate-row">
            <button
              type="button"
              ref={(el) => {
                refs.current[index] = el;
              }}
              className="gate-line"
              aria-expanded={expanded}
              aria-controls={`gate-${gate.id}-evidence`}
              onClick={() => setOpen({ ...open, [gate.id]: !expanded })}
              onKeyDown={(e) => onKey(e, index)}
            >
              <span aria-hidden="true" />
              <code>{gate.id}</code>
              <Badge tone={statusTone(gate.status)} label={STATUS_WORD[gate.status]} />
              <span>{gate.reason}</span>
              <span className="small faint">{expanded ? "hide evidence" : "evidence"}</span>
              <span className="small faint">{lineRef(gate.source)}</span>
            </button>
            {expanded ? <GateEvidence gate={gate} /> : null}
          </li>
        );
      })}
      <li className="small faint gate-note">
        <EvidencePill info={RECORD} /> Statuses come only from records: tracker Status log, §2 and
        the quoted decision rows. Nothing here is a measured result.
      </li>
    </ul>
  );
}
