// Theme: dark first (Switchyard, D-067; docs/design/tokens.json default_theme); a manual toggle stored
// in localStorage. Storage access is wrapped: private modes and blocked storage must not break.

export type Theme = "light" | "dark";
const KEY = "graybench.theme";
export const DEFAULT_THEME: Theme = "dark";

export function storedTheme(): Theme | null {
  try {
    const value = window.localStorage.getItem(KEY);
    return value === "light" || value === "dark" ? value : null;
  } catch {
    return null;
  }
}

export function effectiveTheme(): Theme {
  return storedTheme() ?? DEFAULT_THEME;
}

export function applyTheme(theme: Theme | null): void {
  const root = document.documentElement;
  if (theme) root.dataset["theme"] = theme;
  else delete root.dataset["theme"];
}

export function saveTheme(theme: Theme): void {
  applyTheme(theme);
  try {
    window.localStorage.setItem(KEY, theme);
  } catch {
    // storage unavailable: the choice lasts for this page only
  }
}
