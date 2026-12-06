import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "../design/fonts";
import "../design/tokens.css";
import "../design/typography.css";
import "../design/base.css";
import "../design/components.css";
import { applyTheme, storedTheme } from "../lib/theme";
import { App } from "./App";

applyTheme(storedTheme());

const root = document.getElementById("root");
if (root) {
  createRoot(root).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}
