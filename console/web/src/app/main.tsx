// Scaffold entry (task C2 Phase 2): tokens, fonts and base styles load; the AppShell and the
// screens are added by the next commits of this task.
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "../design/fonts";
import "../design/tokens.css";
import "../design/typography.css";
import "../design/base.css";
import { applyTheme, storedTheme } from "../lib/theme";

applyTheme(storedTheme());

const root = document.getElementById("root");
if (root) {
  createRoot(root).render(
    <StrictMode>
      <main className="screen">
        <h1>GrayBench Console</h1>
        <p className="muted">
          Scaffold (P-M12.2): the shell and the screens arrive in the next commits.
        </p>
      </main>
    </StrictMode>,
  );
}
