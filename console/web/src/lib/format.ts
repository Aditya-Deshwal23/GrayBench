// Number and time formatting. Units belong in headers and labels; unknown is "—", never 0.
import { DIGITS, LARGE_MS, MILLI, PERCENT, S_PER_MIN, SHORT_SHA256, SMALL_MS } from "./constants";

const LOCALE = "en-GB";

export function formatNumber(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return value.toLocaleString(LOCALE, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

/** Milliseconds with precision that follows the size (0.64, 21.7, 206). */
export function formatMs(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  if (value < SMALL_MS) return formatNumber(value, DIGITS.msSmall);
  if (value < LARGE_MS) return formatNumber(value, DIGITS.ms);
  return formatNumber(value, 0);
}

export function formatInt(value: number | null | undefined): string {
  return formatNumber(value, 0);
}

export function formatMillicores(cores: number | null | undefined): string {
  if (cores === null || cores === undefined) return "—";
  return formatNumber(cores * MILLI, 0);
}

export function formatPct(value: number | null | undefined, digits: number = DIGITS.pct): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  return `${sign}${formatNumber(Math.abs(value), digits)} %`;
}

export function formatShare(fraction: number | null | undefined): string {
  if (fraction === null || fraction === undefined) return "—";
  return `${formatNumber(fraction * PERCENT, 0)} %`;
}

/** m:ss of a run clock in seconds. */
export function formatClock(seconds: number): string {
  const whole = Math.max(0, Math.floor(seconds));
  const m = Math.floor(whole / S_PER_MIN);
  const s = whole % S_PER_MIN;
  return `${m}:${String(s).padStart(2, "0")}`;
}

/** "8 Dec 2026" for a YYYY-MM-DD date (UTC). */
export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(`${value.slice(0, 10)}T00:00:00Z`);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString(LOCALE, {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

/** "10 Dec 2026, 14:03:07 UTC" for an ISO timestamp. */
export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  const day = date.toLocaleDateString(LOCALE, {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
  const time = date.toLocaleTimeString(LOCALE, { hour12: false, timeZone: "UTC" });
  return `${day}, ${time} UTC`;
}

export function shortHash(sha: string | null | undefined, length = SHORT_SHA256): string {
  return sha ? `${sha.slice(0, length)}…` : "—";
}

/** "envoy-graybench-graybench-78cbb3a0-…-fftqf" → "envoy-…-fftqf"; "svc-6b66f79-cbfpw" → "svc-…-cbfpw". */
export function shortPod(name: string): string {
  const parts = name.split("-");
  const tail = parts.at(-1) ?? name;
  return parts.length > 2 ? `${parts[0]}-…-${tail}` : name;
}
