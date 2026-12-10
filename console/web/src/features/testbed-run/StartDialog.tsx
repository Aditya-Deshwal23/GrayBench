// The confirmation before the one action of the console (ui-context UI-A3 §2 item 7): it names the
// target, the profile, rate, duration, seed, "no fault" and "not a measurement" — all from the
// server's profile. Only "Start run" sends POST /v1/demo/runs; nothing starts on page load.
import * as Dialog from "@radix-ui/react-dialog";
import { RocketIcon, XIcon } from "@primer/octicons-react";
import type { Preflight } from "../../api/queries";
import { KeyValueList } from "../../components/KeyValueList";
import { ICON_PX } from "../../lib/constants";
import { Tag } from "../../components/Tag";
import { profileItems } from "./ProfileFacts";

export function StartDialog({
  open,
  onOpenChange,
  profile,
  starting,
  onConfirm,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  profile: Preflight["profile"];
  starting: boolean;
  onConfirm: () => void;
}) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="dialog-overlay overlay" />
        <Dialog.Content className="dialog overlay" aria-describedby="start-what">
          <div className="dialog-head">
            <Dialog.Title asChild>
              <h2>Start a testbed run?</h2>
            </Dialog.Title>
            <Dialog.Close asChild>
              <button
                type="button"
                className="btn btn-quiet icon-btn"
                aria-label="Close without starting"
              >
                <XIcon size={ICON_PX} aria-hidden="true" />
              </button>
            </Dialog.Close>
          </div>
          <div className="dialog-body">
            <div className="row">
              <Tag kind="testbed" />
              <strong>{profile.label}</strong>
            </div>
            <p id="start-what">
              This sends real traffic to the kind cluster <code>{profile.target_context}</code> on{" "}
              {profile.machine}. It is a functional check of the testbed, not a measurement and not
              a research result; it is never used as experiment data.
            </p>
            <KeyValueList items={profileItems(profile)} label="What the run will do" />
          </div>
          <div className="dialog-foot">
            <Dialog.Close asChild>
              <button type="button" className="btn">
                Cancel
              </button>
            </Dialog.Close>
            <button
              type="button"
              className="btn btn-primary"
              onClick={onConfirm}
              disabled={starting}
            >
              <RocketIcon size={ICON_PX} aria-hidden="true" />
              {starting ? "Starting…" : "Start run"}
            </button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
