// Inspector drawer (360 px, right): provenance and row detail. "." toggles, Esc closes, focus is
// trapped while open (Radix dialog). Opened by selecting a table row or a provenance chip.
import * as Dialog from "@radix-ui/react-dialog";
import { XIcon } from "@primer/octicons-react";
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { CopyCommand } from "./CopyCommand";
import { KeyValueList, type KV } from "./KeyValueList";

export interface InspectorContent {
  title: string;
  subtitle?: string;
  items: readonly KV[];
  body?: ReactNode;
  copy?: string;
}

interface InspectorApi {
  content: InspectorContent | null;
  open: boolean;
  show: (content: InspectorContent) => void;
  toggle: () => void;
  close: () => void;
}

const Ctx = createContext<InspectorApi | null>(null);

const EMPTY: InspectorContent = {
  title: "Inspector",
  items: [],
  body: (
    <p className="muted">
      Select a table row or a provenance chip to see its source path, SHA-256 and generated_at.
    </p>
  ),
};

export function InspectorProvider({ children }: { children: ReactNode }) {
  const [content, setContent] = useState<InspectorContent | null>(null);
  const [open, setOpen] = useState(false);
  const show = useCallback((next: InspectorContent) => {
    setContent(next);
    setOpen(true);
  }, []);
  const toggle = useCallback(() => setOpen((v) => !v), []);
  const close = useCallback(() => setOpen(false), []);
  const value = useMemo(
    () => ({ content, open, show, toggle, close }),
    [content, open, show, toggle, close],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useInspector(): InspectorApi {
  const api = useContext(Ctx);
  if (!api) throw new Error("useInspector outside InspectorProvider");
  return api;
}

export function InspectorDrawer() {
  const { content, open, close } = useInspector();
  const shown = content ?? EMPTY;
  return (
    <Dialog.Root open={open} onOpenChange={(next) => (next ? undefined : close())}>
      <Dialog.Portal>
        <Dialog.Content className="drawer-right overlay" aria-describedby={undefined}>
          <div className="drawer-head">
            <Dialog.Title asChild>
              <h2>{shown.title}</h2>
            </Dialog.Title>
            <Dialog.Close asChild>
              <button type="button" className="btn btn-quiet icon-btn" aria-label="Close inspector">
                <XIcon size={16} aria-hidden="true" />
              </button>
            </Dialog.Close>
          </div>
          <div className="drawer-body">
            {shown.subtitle ? <p className="small muted">{shown.subtitle}</p> : null}
            {shown.copy ? <CopyCommand command={shown.copy} label="identifier" /> : null}
            {shown.items.length ? <KeyValueList items={shown.items} label={shown.title} /> : null}
            {shown.body}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
