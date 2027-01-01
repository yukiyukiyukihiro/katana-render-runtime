import type { ExecFileSyncOptionsWithStringEncoding } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
export const FINGERPRINT_SCHEMA = "krr-runtime-bundle-tool-fingerprint-v1" as const;
export const REPOSITORY_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
export const VERSION_PROBE_OPTIONS: ExecFileSyncOptionsWithStringEncoding = {
  cwd: REPOSITORY_ROOT,
  encoding: "utf8",
  env: process.env,
  stdio: ["ignore", "pipe", "pipe"],
};
const SAFE_ENV_NAMES = new Set([
  "PATH",
  "npm_config_user_agent",
  "NODE_ENV",
  "BUN_CONFIG_NO_CLEAR_TERMINAL",
  "SOURCE_DATE_EPOCH",
  "TZ",
  "LANG",
  "LC_ALL",
  "LC_CTYPE",
]);
export const UNSUPPORTED_EXTERNAL_OVERRIDES = [
  "NODE_OPTIONS",
  "NODE_PATH",
  "BUN_OPTIONS",
  "BUN_ENV",
  "BASH_ENV",
  "ENV",
  "SWC_BINARY_PATH",
  "BIOME_BINARY",
  "BIOME_CONFIG_PATH",
  "ROLLUP_NATIVE",
] as const;
const SECRET_NAME = /(?:AUTH|TOKEN|PASSWORD|SECRET|CREDENTIAL|PRIVATE|REGISTRY|KEY)/i;
type ToolIdentity = {
  version: string;
  executableSha256: string;
};
type MoonIdentity = ToolIdentity & {
  wrapperSha256: string;
  utilsSha256: string;
  packageSha256: string;
};
export type RuntimeBundleToolFingerprint = {
  schema: typeof FINGERPRINT_SCHEMA;
  platform: string;
  arch: string;
  tools: {
    bun: ToolIdentity;
    just: ToolIdentity;
    node: ToolIdentity;
    bash: ToolIdentity;
    moon: MoonIdentity;
  };
  environment: { name: string; valueSha256: string }[];
};
export function sha256(bytes: Uint8Array | string): string {
  return createHash("sha256").update(bytes).digest("hex");
}
export function executablePath(name: string): string {
  const pathValue = process.env.PATH;
  if (!pathValue) throw new Error("PATH is unavailable");
  const found = Bun.which(name, { PATH: pathValue, cwd: REPOSITORY_ROOT });
  if (!found) throw new Error(`${name} executable could not be resolved from PATH`);
  return fs.realpathSync(found);
}
export function version(output: string, name: string): string {
  const normalized = output.trim();
  if (!normalized) throw new Error(`${name} version probe returned no output`);
  return normalized;
}
export function environmentFingerprint(): RuntimeBundleToolFingerprint["environment"] {
  return [...SAFE_ENV_NAMES]
    .filter((name) => !SECRET_NAME.test(name) && process.env[name] !== undefined)
    .sort()
    .map((name) => ({ name, valueSha256: sha256(process.env[name] ?? "") }));
}
