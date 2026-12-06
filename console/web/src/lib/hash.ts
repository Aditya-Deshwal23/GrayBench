import { SHORT_SHA } from "./constants";

export function shortSha(sha: string | null | undefined, length = SHORT_SHA): string {
  if (!sha) return "—";
  return sha.slice(0, length);
}
