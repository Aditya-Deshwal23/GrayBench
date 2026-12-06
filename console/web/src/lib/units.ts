// Number formatting with tabular figures; units belong in headers and labels, not in cells.

export function formatNumber(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return value.toLocaleString("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function formatMs(us: number | null | undefined): string {
  if (us === null || us === undefined) return "—";
  return formatNumber(us / 1000, 2);
}

export function formatBytesGiB(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined) return "—";
  return formatNumber(bytes / 1024 ** 3, 1);
}
