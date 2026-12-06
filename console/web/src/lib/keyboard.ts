// Keyboard map (design doc §2/§6): g o / g e / g r / g p / g t / g a; "/" filter; "?" help;
// "[" "]" tabs; "." inspector; "`" event console; Esc closes overlays; ⌘K / Ctrl+K palette.

export function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  if (target.isContentEditable) return true;
  const tag = target.tagName;
  if (tag === "TEXTAREA" || tag === "SELECT") return true;
  if (tag === "INPUT") {
    const type = (target as HTMLInputElement).type;
    return !["checkbox", "radio", "button", "submit", "reset"].includes(type);
  }
  return false;
}

export const SECTION_KEYS: Record<string, string> = {
  o: "/overview",
  e: "/experiments",
  r: "/run-monitor",
  p: "/picker",
  t: "/testbed",
  a: "/audit",
};

export const SHORTCUTS: readonly { keys: string; action: string }[] = [
  { keys: "g o", action: "Overview" },
  { keys: "g e", action: "Experiments" },
  { keys: "g r", action: "Run monitor" },
  { keys: "g p", action: "Picker inspector" },
  { keys: "g t", action: "Testbed" },
  { keys: "g a", action: "Audit" },
  { keys: "⌘K / Ctrl+K", action: "Command palette (navigate or copy only)" },
  { keys: "/", action: "Focus the table filter" },
  { keys: "?", action: "This shortcut sheet" },
  { keys: "[  ]", action: "Previous / next tab" },
  { keys: ".", action: "Toggle the inspector" },
  { keys: "`", action: "Toggle the event console" },
  { keys: "Esc", action: "Close overlays" },
];
