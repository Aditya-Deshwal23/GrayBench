// Ages and timestamps. Ages are computed only from API-host wall-clock values against the browser's
// wall clock, and are labelled as such; monotonic readings are never converted.

export function parseIso(value: string | null | undefined): number | null {
  if (!value) return null;
  const ms = Date.parse(value);
  return Number.isNaN(ms) ? null : ms;
}

/** Age in whole seconds of an ISO timestamp, against `now` (ms). Null if unknown. */
export function ageSeconds(value: string | null | undefined, now: number): number | null {
  const at = parseIso(value);
  if (at === null) return null;
  return Math.max(0, Math.floor((now - at) / 1000));
}

export function formatAge(seconds: number | null): string {
  if (seconds === null) return "—";
  if (seconds < 60) return `${seconds} s ago`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 48) return `${hours} h ago`;
  return `${Math.floor(hours / 24)} d ago`;
}

/** "2026-12-05 15:26:04Z" — the value as recorded, shortened for tables (UTC). */
export function formatStamp(value: string | null | undefined): string {
  if (!value) return "—";
  const match = /^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}:\d{2})/.exec(value);
  if (!match) return value;
  const zone = value.endsWith("Z") ? "Z" : value.slice(-6);
  return `${match[1]} ${match[2]}${zone}`;
}
