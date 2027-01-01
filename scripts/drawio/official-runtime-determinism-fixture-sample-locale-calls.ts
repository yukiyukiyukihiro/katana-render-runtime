import { expect } from "bun:test";
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import path from "node:path";
import { type Context, createContext, runInContext } from "node:vm";
import { installDrawioDeterminism } from "./official-runtime-determinism";
import type { DeterminismChildMode } from "./official-runtime-determinism-child";
export const FIXED_NOW = Date.parse("2026-01-01T00:00:00.000Z");
const SHARED_DOM_BROWSER_GLOBALS =
  readFileSync(
    new URL(
      "../../crates/katana-render-runtime/src/markdown/mermaid_renderer/js_runtime/browser_globals.js",
      import.meta.url,
    ),
    "utf8",
  ) +
  "\n" +
  readFileSync(
    new URL(
      "../../crates/katana-render-runtime/src/markdown/mermaid_renderer/js_runtime/browser_style_globals.js",
      import.meta.url,
    ),
    "utf8",
  );
export const EMBEDDED_DRAWIO_GLOBALS =
  readFileSync(
    new URL(
      "../../crates/katana-render-runtime/src/markdown/drawio_renderer/js_runtime/drawio_globals.js",
      import.meta.url,
    ),
    "utf8",
  ) +
  "\n" +
  readFileSync(
    new URL(
      "../../crates/katana-render-runtime/src/markdown/drawio_renderer/js_runtime/drawio_node_classes.js",
      import.meta.url,
    ),
    "utf8",
  );
type DeterminismSample = {
  clock: number;
  randoms: number[];
};
function sampleInChild(mode: DeterminismChildMode, timezone: string, locale?: string): string {
  const result = spawnSync(
    process.execPath,
    [path.join(import.meta.dir, "official-runtime-determinism-child.ts"), mode],
    {
      env: { ...process.env, TZ: timezone, ...(locale ? { LANG: locale, LC_ALL: locale } : {}) },
      encoding: "utf8",
    },
  );
  expect(result.status).toBe(0);
  expect(result.stderr).toBe("");
  return result.stdout;
}
export function sampleDateCallInTimezone(timezone: string): string {
  return sampleInChild("date-call", timezone);
}
export function sampleDateToStringInTimezone(timezone: string): string {
  return sampleInChild("date-string", timezone);
}
export function sampleLocaleCalls(
  timezone: string,
  locale: string,
): {
  date: string;
  string: string;
  time: string;
} {
  return JSON.parse(sampleInChild("locale", timezone, locale)) as {
    date: string;
    string: string;
    time: string;
  };
}
export function sampleFormattedPlaceholderInTimezone(timezone: string): string {
  return sampleInChild("formatted", timezone);
}
type Runtime = {
  createContext: () => Context;
};
export function createSharedDomContext(): Context {
  const context = createContext({});
  runInContext(SHARED_DOM_BROWSER_GLOBALS, context);
  return context;
}
export function createEmbeddedDrawioContext(): Context {
  const context = createContext({ document: { referrer: "" } });
  runInContext(SHARED_DOM_BROWSER_GLOBALS, context);
  return context;
}
export function createOfficialRendererContext(): Context {
  const context = createContext({});
  const serializedInstall = `(${installDrawioDeterminism.toString()})();`;
  runInContext(serializedInstall, context);
  return context;
}
export function sampleDeterminism(context: Context, randomCount: number): DeterminismSample {
  return runInContext(
    `({
      clock: Date.now(),
      randoms: Array.from({ length: ${randomCount} }, () => Math.random()),
    })`,
    context,
  ) as DeterminismSample;
}
export const RUNTIMES: Runtime[] = [
  { createContext: createSharedDomContext },
  { createContext: createOfficialRendererContext },
];
