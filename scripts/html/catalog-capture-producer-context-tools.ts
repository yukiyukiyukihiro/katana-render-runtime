import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileSha256 } from "../mermaid/mermaid-pair-manifest";
import { captureNativeSourceManifest } from "../mermaid/native-source-manifest";
import {
  collectRuntimeBundleToolFingerprint,
  type RuntimeBundleToolFingerprint,
} from "../runtime-bundles/runtime-bundle-tool-fingerprint";
import {
  type CatalogCaptureProducerContext,
  capturePlaywrightFiles,
  type FontEnvironment,
} from "./catalog-capture-producer-context-font-environment";
export function captureCatalogProducerContext(
  outputDirectory: string,
  role: "before" | "after",
  repositoryRoot = path.resolve("."),
): CatalogCaptureProducerContext {
  const source = captureNativeSourceManifest(repositoryRoot);
  const sourcePath = path.join(outputDirectory, `catalog-source-manifest-${role}.json`);
  const sourceBytes = Buffer.from(`${JSON.stringify(source)}\n`);
  fs.writeFileSync(sourcePath, sourceBytes, { flag: "wx" });
  const sourceSha256 = fileSha256(sourcePath);
  const playwrightFiles = capturePlaywrightFiles();
  const fontEnvironment = captureFontEnvironment(repositoryRoot);
  return {
    schema: "krr-html84-capture-producer-context-v1",
    role,
    sourceManifest: { path: sourcePath, sha256: sourceSha256, digest: source.digest },
    tools: collectRuntimeBundleToolFingerprint(),
    playwrightFiles,
    os: { release: os.release(), version: os.version() },
    fontEnvironment,
  };
}
export function captureFontEnvironment(repositoryRoot: string): FontEnvironment {
  const output = execFileSync(
    "python3",
    ["scripts/release/native_coverage_result_cli.py", "--repo", repositoryRoot, "font-context"],
    { cwd: repositoryRoot, encoding: "utf8" },
  );
  const value: unknown = JSON.parse(output);
  if (!isFontEnvironment(value)) throw new Error("invalid font environment context");
  return value;
}
export function isFontEnvironment(value: unknown): value is FontEnvironment {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const environment = value as Record<string, unknown>;
  return (
    environment.schema === "krr-font-environment-v1" &&
    typeof environment.cacheable === "boolean" &&
    typeof environment.platform === "string" &&
    (environment.cacheable
      ? /^[0-9a-f]{64}$/.test(String(environment.inventorySha256))
      : environment.inventorySha256 === "unavailable" ||
        /^[0-9a-f]{64}$/.test(String(environment.inventorySha256))) &&
    typeof environment.recordCount === "number" &&
    Number.isSafeInteger(environment.recordCount) &&
    environment.recordCount >= 0 &&
    Array.isArray(environment.missReasons) &&
    environment.missReasons.every((reason) => typeof reason === "string") &&
    typeof environment.pythonVersion === "string" &&
    (environment.cacheable
      ? environment.recordCount > 0 &&
        environment.missReasons.length === 0 &&
        /^[0-9a-f]{64}$/.test(String(environment.pythonExecutableSha256))
      : environment.pythonExecutableSha256 === undefined ||
        /^[0-9a-f]{64}$/.test(String(environment.pythonExecutableSha256)))
  );
}
export function isTools(value: unknown): value is RuntimeBundleToolFingerprint {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const tools = value as Record<string, unknown>;
  if (
    tools.schema !== "krr-runtime-bundle-tool-fingerprint-v1" ||
    typeof tools.platform !== "string" ||
    typeof tools.arch !== "string" ||
    !Array.isArray(tools.environment)
  )
    return false;
  const identities = tools.tools;
  if (typeof identities !== "object" || identities === null || Array.isArray(identities))
    return false;
  const identityRecord = identities as Record<string, unknown>;
  if (
    !isToolIdentity(identityRecord.bun) ||
    !isToolIdentity(identityRecord.just) ||
    !isToolIdentity(identityRecord.node) ||
    !isToolIdentity(identityRecord.bash) ||
    !isToolIdentity(identityRecord.moon, ["wrapperSha256", "utilsSha256", "packageSha256"])
  )
    return false;
  return tools.environment.every((entry) => {
    if (typeof entry !== "object" || entry === null || Array.isArray(entry)) return false;
    const environment = entry as Record<string, unknown>;
    return (
      typeof environment.name === "string" && /^[0-9a-f]{64}$/.test(String(environment.valueSha256))
    );
  });
}
function isToolIdentity(value: unknown, extraKeys: string[] = []): boolean {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const identity = value as Record<string, unknown>;
  return (
    typeof identity.version === "string" &&
    /^[0-9a-f]{64}$/.test(String(identity.executableSha256)) &&
    extraKeys.every((key) => /^[0-9a-f]{64}$/.test(String(identity[key])))
  );
}
