// vitest + jsdom setup: browser APIs jsdom lacks, provided as minimal stand-ins (no data).
import { cleanup } from "@testing-library/react";
import { afterEach, expect } from "vitest";

afterEach(() => cleanup());

if (!window.matchMedia) {
  window.matchMedia = (query: string) =>
    ({
      matches: false,
      media: query,
      onchange: null,
      addListener: () => undefined,
      removeListener: () => undefined,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      dispatchEvent: () => false,
    }) as MediaQueryList;
}
if (!("ResizeObserver" in window)) {
  (window as unknown as { ResizeObserver: unknown }).ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}

// In-house DOM matchers (jest-dom is not in D-046's list): toBeInTheDocument, toHaveTextContent,
// toHaveAttribute.
interface DomMatchers<R = unknown> {
  toBeInTheDocument(): R;
  toHaveTextContent(text: string | RegExp): R;
  toHaveAttribute(name: string, value?: string): R;
}
/* eslint-disable @typescript-eslint/no-empty-object-type, @typescript-eslint/no-unused-vars --
   module augmentation must repeat vitest's own `Matchers<R, T>` type parameters exactly */
declare module "vitest" {
  interface Matchers<
    R extends void | Promise<void> = void | Promise<void>,
    T = unknown,
  > extends DomMatchers<R> {}
}
/* eslint-enable @typescript-eslint/no-empty-object-type, @typescript-eslint/no-unused-vars */

expect.extend({
  toBeInTheDocument(received: unknown) {
    const pass = received instanceof Node && received.ownerDocument?.contains(received) === true;
    return { pass, message: () => `expected element ${pass ? "not " : ""}to be in the document` };
  },
  toHaveTextContent(received: unknown, expected: string | RegExp) {
    const text = received instanceof Node ? (received.textContent ?? "").replace(/\s+/g, " ") : "";
    const pass = typeof expected === "string" ? text.includes(expected) : expected.test(text);
    return {
      pass,
      message: () =>
        `expected text "${text.slice(0, 300)}" ${pass ? "not " : ""}to contain ${String(expected)}`,
    };
  },
  toHaveAttribute(received: unknown, name: string, value?: string) {
    const actual = received instanceof Element ? received.getAttribute(name) : null;
    const pass = actual !== null && (value === undefined || actual === value);
    return {
      pass,
      message: () => `expected attribute ${name}=${String(value)}; got ${String(actual)}`,
    };
  },
});
