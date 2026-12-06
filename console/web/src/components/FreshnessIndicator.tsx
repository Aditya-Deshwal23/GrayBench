// Freshness: icon + "3 s ago" (API host clock vs this browser on the same machine); stale when the
// age exceeds 2× the source's update period (ui-context §6). aria-live off to avoid chatter.
import { AlertIcon, ClockIcon } from "@primer/octicons-react";
import { STALE_FACTOR } from "../lib/constants";
import { ageSeconds, formatAge } from "../lib/time";
import { useNow } from "../lib/useNow";

const TICK_MS = 1000;

export function isStale(age: number | null, periodMs: number): boolean {
  return age !== null && age * TICK_MS > STALE_FACTOR * periodMs;
}

export function FreshnessIndicator({
  at,
  periodMs,
  label,
}: {
  at: string | null | undefined;
  periodMs: number;
  label?: string;
}) {
  const now = useNow(TICK_MS);
  const age = ageSeconds(at, now);
  const stale = isStale(age, periodMs);
  const text =
    age === null
      ? "no data yet"
      : stale
        ? `stale, ${formatAge(age).replace(" ago", " old")}`
        : formatAge(age);
  return (
    <span className="fresh" data-stale={stale} title={label}>
      {stale ? (
        <AlertIcon size={16} aria-hidden="true" />
      ) : (
        <ClockIcon size={16} aria-hidden="true" />
      )}
      <span>
        {label ? <span className="visually-hidden">{label}: </span> : null}
        {text}
      </span>
    </span>
  );
}
