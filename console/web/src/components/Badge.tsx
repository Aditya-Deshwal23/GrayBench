// Status badge: icon + word, always (colour is never the only carrier).
import {
  AlertIcon,
  CheckCircleIcon,
  CircleIcon,
  DotFillIcon,
  SkipIcon,
  SyncIcon,
  XCircleIcon,
  type Icon,
} from "@primer/octicons-react";

export type Tone = "ok" | "warn" | "serious" | "critical" | "neutral" | "active";

const ICONS: Record<Tone, Icon> = {
  ok: CheckCircleIcon,
  warn: AlertIcon,
  serious: AlertIcon,
  critical: XCircleIcon,
  neutral: CircleIcon,
  active: SyncIcon,
};

export function Badge({ tone, label, icon }: { tone: Tone; label: string; icon?: Icon }) {
  const Glyph = icon ?? ICONS[tone];
  return (
    <span className="badge" data-tone={tone}>
      <Glyph size={16} aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}

export type StepState = "pending" | "active" | "done" | "failed" | "skipped" | "unknown";

const STEP_ICONS: Record<StepState, Icon> = {
  pending: CircleIcon,
  active: DotFillIcon,
  done: CheckCircleIcon,
  failed: XCircleIcon,
  skipped: SkipIcon,
  unknown: AlertIcon,
};

/** The icon of a step or check state, with its word for assistive technology (unless the same word
 *  is printed right beside it: `decorative`). */
export function StateIcon({
  state,
  word,
  decorative = false,
}: {
  state: StepState;
  word: string;
  decorative?: boolean;
}) {
  const Glyph = STEP_ICONS[state];
  return (
    <span
      className="state-icon"
      data-state={state}
      title={word}
      aria-hidden={decorative || undefined}
    >
      <Glyph size={16} aria-hidden="true" />
      {decorative ? null : <span className="visually-hidden">{word}</span>}
    </span>
  );
}
