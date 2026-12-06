// Small helpers shared by the Overview panels (no numeric literals: constants live in src/lib).
import type { Schemas } from "../../api/client";

type LineRef = Schemas["LineRef"];

export function lineRef(ref: LineRef | null | undefined): string {
  if (!ref) return "—";
  if (ref.line === null || ref.line === undefined) return ref.path;
  return ref.line_end ? `${ref.path}:${ref.line}–${ref.line_end}` : `${ref.path}:${ref.line}`;
}

export function yesNo(value: boolean | null | undefined): string | null {
  if (value === null || value === undefined) return null;
  return value ? "yes" : "no";
}

/** "graybench/svc:ce827b925d94" → "ce827b925d94"; digests are cut ("…@sha256:…"). */
export function imageTag(image: string | null | undefined): string {
  if (!image) return "—";
  const withoutDigest = image.split("@")[0] ?? image;
  const colon = withoutDigest.lastIndexOf(":");
  return colon > withoutDigest.lastIndexOf("/") ? withoutDigest.slice(colon + 1) : "latest";
}
