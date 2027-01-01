import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import type { ObservedBrowserIdentity } from "./raster-browser-observation";
import { physicalFileIdentity } from "./raster-comparison-binding";
import type { JsonInput, JsonObject } from "./raster-json-input";
import type { RasterFileIdentity } from "./raster-production-binding";
import type { RasterProductionSessionOptions } from "./raster-production-session-options";
export function pinAssets(
  ctxFiles: Map<string, RasterFileIdentity>,
  assets: Array<{ path: string; sha256: string }>,
) {
  for (const asset of assets) {
    const observed = pin(ctxFiles, path.resolve(asset.path));
    if (observed.sha256 !== asset.sha256)
      throw new Error(`Consumed raster runtime asset differs: ${asset.path}`);
  }
}
export function pin(ctxFiles: Map<string, RasterFileIdentity>, filePath: string) {
  const identity = physicalFileIdentity(filePath),
    before = ctxFiles.get(filePath);
  if (before !== undefined && !isDeepStrictEqual(before, identity))
    throw new Error(`Raster observed file changed: ${filePath}`);
  ctxFiles.set(filePath, identity);
  return identity;
}
export function validateBrowserObservation(
  ctxFiles: Map<string, RasterFileIdentity>,
  observation: ObservedBrowserIdentity,
) {
  // 返却値は同じownBrowser CDPとreadonly OS collectorの実測からのみ生成される。
  if (
    observation.endpoint.kind !== "browser" ||
    !path.isAbsolute(observation.observationPath) ||
    observation.pid <= 0 ||
    observation.producerPid !== process.pid ||
    !observation.startIdentity ||
    !observation.producerStartIdentity ||
    !observation.parentChain.some(
      (row) => row.pid === process.pid && row.startIdentity === observation.producerStartIdentity,
    ) ||
    observation.argv[0] !== observation.endpoint.before.path ||
    !isDeepStrictEqual(pin(ctxFiles, observation.endpoint.before.path), observation.endpoint.before)
  ) {
    throw new Error("Missing legitimate externally pinned actual browser identity");
  }
  pin(ctxFiles, observation.observationPath);
}
export function browserIdentityCore(observation: ObservedBrowserIdentity) {
  const { observationPath: _rawEvidencePath, ...identity } = observation;
  return identity;
}
export function parseRasterSessionConfig(value: JsonInput): RasterProductionSessionOptions {
  const root = sessionObject(value, [
    "schema",
    "diagnosticOnly",
    "accepted",
    "role",
    "attempt",
    "nonce",
    "inventory",
    "outputDir",
    "observerPython",
    "endpoints",
  ]);
  if (
    root.schema !== "katana-mermaid-raster-producer-input-v1" ||
    root.diagnosticOnly !== true ||
    root.accepted !== false ||
    (root.role !== "official" && root.role !== "candidate") ||
    !Array.isArray(root.inventory) ||
    !Array.isArray(root.endpoints)
  ) {
    throw new Error("Invalid externally pinned raster producer config");
  }
  const endpoints = parseRasterSessionEndpoints(root.endpoints);
  return {
    role: root.role,
    attempt: sessionAbsolute(root.attempt),
    nonce: sessionText(root.nonce),
    inventory: root.inventory.map(sessionText),
    outputDir: sessionAbsolute(root.outputDir),
    observerPython: sessionAbsolute(root.observerPython),
    endpoints,
  };
}
export function parseRasterSessionEndpoints(
  value: JsonInput,
): RasterProductionSessionOptions["endpoints"] {
  if (!Array.isArray(value)) throw new Error("Raster producer endpoints must be an array");
  return value.map((item: JsonInput) => {
    const row = sessionObject(item, ["name", "kind", "version", "path"]),
      kind = row.kind;
    if (
      kind !== "producer" &&
      kind !== "playwright" &&
      kind !== "lock" &&
      kind !== "runtime" &&
      kind !== "font" &&
      kind !== "config"
    ) {
      throw new Error("Browser identity cannot be supplied in static producer config");
    }
    return {
      name: sessionText(row.name),
      kind,
      version: sessionText(row.version),
      path: sessionAbsolute(row.path),
    };
  });
}
export function sessionObject(value: JsonInput, keys: string[]): JsonObject {
  if (
    value === null ||
    typeof value !== "object" ||
    Array.isArray(value) ||
    !isDeepStrictEqual(Object.keys(value).sort(), [...keys].sort())
  )
    throw new Error("Unexpected raster producer config fields");
  return value as JsonObject;
}
function sessionText(value: JsonInput): string {
  if (typeof value !== "string" || value === "")
    throw new Error("Missing raster producer config text");
  return value;
}
export function sessionAbsolute(value: JsonInput) {
  const result = sessionText(value);
  if (!path.isAbsolute(result) || path.resolve(result) !== result)
    throw new Error("Absolute raster producer config path required");
  return result;
}
