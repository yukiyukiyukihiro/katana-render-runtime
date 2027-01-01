import { keys, object, text } from "./raster-comparison-binding-role-config-input";
import type { JsonInput } from "./raster-json-input";
import {
  parseRasterFileIdentity,
  type RasterEndpoint,
  type RasterFileIdentity,
  sameRasterFileIdentity,
} from "./raster-production-binding";
export function requireBrowserProcess(value: JsonInput, endpoints: RasterEndpoint[]) {
  const process = object(value, "trusted browser process closure");
  keys(process, [
    "pid",
    "startIdentity",
    "producerPid",
    "producerStartIdentity",
    "parentChain",
    "executable",
    "argv",
    "version",
    "beforeEndEqual",
    "producerExitCode",
    "reaped",
    "groupGone",
  ]);
  const pid = positiveInteger(process.pid),
    producerPid = positiveInteger(process.producerPid);
  text(process.startIdentity);
  const producerStart = text(process.producerStartIdentity);
  if (
    pid === producerPid ||
    !Array.isArray(process.parentChain) ||
    process.parentChain.length === 0
  ) {
    throw new Error("Trusted browser has no producer ancestry");
  }
  const parents = process.parentChain.map((value: JsonInput) => {
    const parent = object(value, "browser parent");
    keys(parent, ["pid", "startIdentity"]);
    return { pid: positiveInteger(parent.pid), startIdentity: text(parent.startIdentity) };
  });
  if (
    new Set(parents.map((row) => row.pid)).size !== parents.length ||
    parents.some((row) => row.pid === pid) ||
    !parents.some((row) => row.pid === producerPid && row.startIdentity === producerStart)
  ) {
    throw new Error("Trusted browser producer ancestry differs");
  }
  const browser = endpoints.filter((row) => row.kind === "browser");
  const browserEndpoint = browser[0];
  let executable: RasterFileIdentity;
  try {
    executable = parseRasterFileIdentity(process.executable);
  } catch {
    throw new Error("Missing or inconsistent trusted browser process evidence");
  }
  if (
    browser.length !== 1 ||
    browserEndpoint === undefined ||
    !sameRasterFileIdentity(executable, browserEndpoint.end) ||
    process.version !== browserEndpoint.version ||
    !Array.isArray(process.argv) ||
    process.argv.length === 0 ||
    process.argv.some((value: JsonInput) => typeof value !== "string" || value.length === 0) ||
    process.argv[0] !== browserEndpoint.end.path ||
    process.beforeEndEqual !== true ||
    process.producerExitCode !== 0 ||
    process.reaped !== true ||
    process.groupGone !== true
  ) {
    throw new Error("Missing or inconsistent trusted browser process evidence");
  }
}
function positiveInteger(value: JsonInput): number {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value <= 0)
    throw new Error("Invalid trusted process identity");
  return value;
}
export function sameEndpointList(value: JsonInput, expected: RasterEndpoint[]): boolean {
  if (!Array.isArray(value) || value.length !== expected.length) return false;
  return value.every((candidate, index) => {
    const target = expected[index];
    if (target === undefined) return false;
    try {
      const row = object(candidate, "observed raster endpoint");
      keys(row, ["name", "kind", "version", "before", "end"]);
      const before = parseRasterFileIdentity(row.before);
      const end = parseRasterFileIdentity(row.end);
      return (
        text(row.name) === target.name &&
        row.kind === target.kind &&
        text(row.version) === target.version &&
        sameRasterFileIdentity(before, target.before) &&
        sameRasterFileIdentity(end, target.end)
      );
    } catch {
      return false;
    }
  });
}
