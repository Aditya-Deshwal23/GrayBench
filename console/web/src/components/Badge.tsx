// Status badge: icon + word, always (design language §6; colour is never the only carrier).
import {
  AlertIcon,
  BlockedIcon,
  CheckCircleIcon,
  CircleIcon,
  ClockIcon,
  LockIcon,
  SyncIcon,
  XCircleIcon,
  type Icon,
} from "@primer/octicons-react";

export type Tone = "ok" | "warn" | "serious" | "critical" | "neutral" | "planned" | "sealed";

const ICONS: Record<Tone, Icon> = {
  ok: CheckCircleIcon,
  warn: AlertIcon,
  serious: BlockedIcon,
  critical: XCircleIcon,
  neutral: CircleIcon,
  planned: ClockIcon,
  sealed: LockIcon,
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

/** Tracker / gate status words mapped to a tone; the word itself is always shown verbatim. */
export function statusTone(status: string | null | undefined): Tone {
  const s = (status ?? "").toLowerCase();
  if (s === "blocked") return "serious";
  if (s.startsWith("done") || s === "decided" || s === "ok" || s === "pass") return "ok";
  if (s.includes("fail") || s.includes("error") || s.startsWith("rejected")) return "critical";
  if (s.includes("not accepted") || s.includes("stopped") || s.includes("limitation"))
    return "warn";
  if (s.includes("progress") || s === "running" || s === "in_progress") return "neutral";
  return "neutral";
}

export const ProgressIcon = SyncIcon;
