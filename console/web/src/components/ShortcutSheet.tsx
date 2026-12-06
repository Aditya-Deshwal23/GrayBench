// "?" opens the shortcut sheet (design language §2 keyboard map).
import * as Dialog from "@radix-ui/react-dialog";
import { XIcon } from "@primer/octicons-react";
import { useShell } from "../app/shell-state";
import { SHORTCUTS } from "../lib/keyboard";

export function ShortcutSheet() {
  const { helpOpen, setHelpOpen } = useShell();
  return (
    <Dialog.Root open={helpOpen} onOpenChange={setHelpOpen}>
      <Dialog.Portal>
        <Dialog.Overlay className="dialog-overlay overlay" />
        <Dialog.Content className="dialog overlay" aria-describedby={undefined}>
          <div className="drawer-head">
            <Dialog.Title asChild>
              <h2>Keyboard shortcuts</h2>
            </Dialog.Title>
            <Dialog.Close asChild>
              <button type="button" className="btn btn-quiet icon-btn" aria-label="Close shortcuts">
                <XIcon size={16} aria-hidden="true" />
              </button>
            </Dialog.Close>
          </div>
          <div className="drawer-body">
            <dl className="kv">
              {SHORTCUTS.map((s) => (
                <div key={s.keys} style={{ display: "contents" }}>
                  <dt>
                    <kbd>{s.keys}</kbd>
                  </dt>
                  <dd>{s.action}</dd>
                </div>
              ))}
            </dl>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
