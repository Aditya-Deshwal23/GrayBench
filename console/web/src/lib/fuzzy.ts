// In-house fuzzy matching for the command palette (no dependency): every query character must
// appear in order; consecutive and word-start matches score higher. Returns null when no match.

export function fuzzyScore(query: string, text: string): number | null {
  const q = query.trim().toLowerCase();
  if (!q) return 0;
  const t = text.toLowerCase();
  let score = 0;
  let last = -1;
  for (const ch of q) {
    if (ch === " ") continue;
    const at = t.indexOf(ch, last + 1);
    if (at < 0) return null;
    const start = at === 0 || /[\s/._·-]/.test(t.charAt(at - 1));
    score += at === last + 1 ? 3 : 1;
    if (start) score += 2;
    last = at;
  }
  return score - t.length / 100;
}

export function fuzzyFilter<T>(items: readonly T[], query: string, key: (item: T) => string): T[] {
  const scored: { item: T; score: number }[] = [];
  for (const item of items) {
    const score = fuzzyScore(query, key(item));
    if (score !== null) scored.push({ item, score });
  }
  return scored.sort((a, b) => b.score - a.score).map((s) => s.item);
}
