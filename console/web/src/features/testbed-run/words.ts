// Plain words and tones of a console testbed run's states (never a success look for a failure).
import type { StepState, Tone } from "../../components/Badge";

export type RunStatus = "running" | "passed" | "failed" | "stopped" | "interrupted";

export const STATUS: Record<RunStatus, { tone: Tone; word: string }> = {
  running: { tone: "active", word: "Running" },
  passed: { tone: "ok", word: "Passed" },
  failed: { tone: "critical", word: "Failed" },
  stopped: { tone: "warn", word: "Stopped" },
  interrupted: { tone: "warn", word: "Interrupted" },
};

export const STEP_WORD: Record<StepState, string> = {
  pending: "waiting",
  active: "in progress",
  done: "done",
  failed: "failed",
  skipped: "skipped",
  unknown: "not checked",
};

export const CLEANUP_WORD: Record<string, string> = {
  pending: "Checked when the script has ended",
  confirmed: "Cleaned up",
  leftovers: "Something was left behind",
  not_checked: "Could not be checked",
};

/** A preflight check's state: passed, refused, or not checked (null). */
export function checkState(passed: boolean | null): { state: StepState; word: string } {
  if (passed === true) return { state: "done", word: "passed" };
  if (passed === false) return { state: "failed", word: "refused" };
  return { state: "unknown", word: "not checked" };
}

export function isRunStatus(value: string): value is RunStatus {
  return value in STATUS;
}
