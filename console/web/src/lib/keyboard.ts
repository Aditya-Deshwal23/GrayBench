// Keyboard map (ui-context Amendment 2026-12-10-UI-A3 §4): "g" then a letter opens a page; ⌘K / Ctrl+K
// the command palette; "?" this sheet; Esc closes overlays. The replay has its own keys.

export function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  if (target.isContentEditable) return true;
  const tag = target.tagName;
  if (tag === "TEXTAREA" || tag === "SELECT") return true;
  if (tag === "INPUT") {
    const type = (target as HTMLInputElement).type;
    return !["checkbox", "radio", "button", "submit", "reset", "range"].includes(type);
  }
  return false;
}

export const SHORTCUTS: readonly { keys: string; action: string }[] = [
  { keys: "g o", action: "Overview" },
  { keys: "g t", action: "Testbed" },
  { keys: "g r", action: "Testbed run" },
  { keys: "g y", action: "Traffic replay" },
  { keys: "g s", action: "Results" },
  { keys: "g p", action: "Picker" },
  { keys: "g f", action: "Fault lab (coming later)" },
  { keys: "g e", action: "Experiments (coming later)" },
  { keys: "g a", action: "Audit trail (coming later)" },
  { keys: "⌘K / Ctrl+K", action: "Command palette: find a page" },
  { keys: "?", action: "This shortcut sheet" },
  { keys: "Esc", action: "Close the open dialog" },
  { keys: "Space", action: "Traffic replay: play or pause" },
  { keys: "← →", action: "Traffic replay: one second back or forward (Shift: ten)" },
  { keys: "[  ]", action: "Traffic replay: slower or faster" },
  { keys: "J K", action: "Traffic replay: next or previous request" },
];
