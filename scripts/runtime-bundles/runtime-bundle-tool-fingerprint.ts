import { execFileSync } from "node:child_process";
import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import {
  environmentFingerprint,
  executablePath,
  FINGERPRINT_SCHEMA,
  REPOSITORY_ROOT,
  type RuntimeBundleToolFingerprint,
  sha256,
  UNSUPPORTED_EXTERNAL_OVERRIDES,
  VERSION_PROBE_OPTIONS,
  version,
} from "./runtime-bundle-tool-fingerprint-schema";

export {
  FINGERPRINT_SCHEMA,
  type RuntimeBundleToolFingerprint,
} from "./runtime-bundle-tool-fingerprint-schema";

function resolveMoon(): {
  executable: string;
  wrapper: string;
  utils: string;
  packageJson: string;
} {
  const require = createRequire(import.meta.url);
  const utils = require.resolve("@moonrepo/cli/utils");
  const packageJson = require.resolve("@moonrepo/cli/package.json");
  const wrapper = path.join(path.dirname(packageJson), "moon.js");
  const literalWrapper = path.join(REPOSITORY_ROOT, "node_modules", "@moonrepo", "cli", "moon.js");
  if (fs.realpathSync(wrapper) !== fs.realpathSync(literalWrapper))
    throw new Error("Moon package wrapper resolution differs");
  const bunMoonExe = (require("@moonrepo/cli/utils") as { findMoonExe?: unknown }).findMoonExe;
  if (typeof bunMoonExe !== "function") throw new Error("Moon resolver is unavailable");
  const bunResolved = (bunMoonExe as () => unknown)();
  if (typeof bunResolved !== "string") throw new Error("Moon resolver returned an invalid path");

  const node = executablePath("node");
  // Moon の shebang は PATH 上の Node で動くため、同じ環境で公式 resolver の解決先を照合する。
  const MOON_NODE_PROBE =
    "const { findMoonExe } = require('@moonrepo/cli/utils'); process.stdout.write(JSON.stringify({ execPath: process.execPath, moonExe: findMoonExe(), utilsPath: require.resolve('@moonrepo/cli/utils'), packagePath: require.resolve('@moonrepo/cli/package.json') }));";
  const result = execFileSync("node", ["-e", MOON_NODE_PROBE], VERSION_PROBE_OPTIONS).trim();
  const parsed: unknown = JSON.parse(result);
  if (
    typeof parsed !== "object" ||
    parsed === null ||
    !("execPath" in parsed) ||
    typeof parsed.execPath !== "string" ||
    !("moonExe" in parsed) ||
    typeof parsed.moonExe !== "string" ||
    !("utilsPath" in parsed) ||
    typeof parsed.utilsPath !== "string" ||
    !("packagePath" in parsed) ||
    typeof parsed.packagePath !== "string"
  )
    throw new Error("Node Moon resolver probe returned an invalid record");
  if (
    fs.realpathSync(parsed.execPath) !== node ||
    fs.realpathSync(parsed.moonExe) !== fs.realpathSync(bunResolved) ||
    fs.realpathSync(parsed.utilsPath) !== fs.realpathSync(utils) ||
    fs.realpathSync(parsed.packagePath) !== fs.realpathSync(packageJson)
  )
    throw new Error("Bun and Node Moon resolver contexts disagree");
  return { executable: fs.realpathSync(bunResolved), wrapper, utils, packageJson };
}

function verifySupportedEnvironment(): void {
  const unsupported = UNSUPPORTED_EXTERNAL_OVERRIDES.filter(
    (name) => (process.env[name] ?? "").length > 0,
  );
  if (unsupported.length > 0)
    throw new Error(`unsupported external override: ${unsupported.join(",")}`);
  if (
    Object.entries(process.env).some(
      ([name, value]) => (name.startsWith("LD_") || name.startsWith("DYLD_")) && Boolean(value),
    )
  )
    throw new Error("unsupported dynamic loader override");
}
export function collectRuntimeBundleToolFingerprint(): RuntimeBundleToolFingerprint {
  verifySupportedEnvironment();
  const just = executablePath("just");
  const node = executablePath("node");
  const bash = executablePath("bash");
  const moon = resolveMoon();
  const moonPackage: unknown = JSON.parse(fs.readFileSync(moon.packageJson, "utf8"));
  if (
    typeof moonPackage !== "object" ||
    moonPackage === null ||
    !("version" in moonPackage) ||
    typeof moonPackage.version !== "string"
  )
    throw new Error("Moon package version is unavailable");
  const moonVersion = version(
    execFileSync(
      "node",
      ["node_modules/@moonrepo/cli/moon.js", "--version"],
      VERSION_PROBE_OPTIONS,
    ),
    "moon",
  );
  if (!moonVersion.includes(moonPackage.version))
    throw new Error("Moon package and executable versions disagree");
  return {
    schema: FINGERPRINT_SCHEMA,
    platform: process.platform,
    arch: process.arch,
    tools: {
      bun: {
        version: Bun.version,
        executableSha256: sha256(fs.readFileSync(fs.realpathSync(process.execPath))),
      },
      just: {
        version: version(execFileSync("just", ["--version"], VERSION_PROBE_OPTIONS), "just"),
        executableSha256: sha256(fs.readFileSync(just)),
      },
      node: {
        version: version(execFileSync("node", ["--version"], VERSION_PROBE_OPTIONS), "node"),
        executableSha256: sha256(fs.readFileSync(node)),
      },
      bash: {
        version: version(execFileSync("bash", ["--version"], VERSION_PROBE_OPTIONS), "bash"),
        executableSha256: sha256(fs.readFileSync(bash)),
      },
      moon: {
        version: moonVersion,
        executableSha256: sha256(fs.readFileSync(moon.executable)),
        wrapperSha256: sha256(fs.readFileSync(moon.wrapper)),
        utilsSha256: sha256(fs.readFileSync(moon.utils)),
        packageSha256: sha256(fs.readFileSync(moon.packageJson)),
      },
    },
    environment: environmentFingerprint(),
  };
}
function runtimeBundleToolFingerprintJson(): string {
  return `${JSON.stringify(collectRuntimeBundleToolFingerprint())}\n`;
}
if (import.meta.main) {
  try {
    process.stdout.write(runtimeBundleToolFingerprintJson());
  } catch {
    process.stderr.write("runtime bundle tool fingerprint resolution failed\n");
    process.exitCode = 1;
  }
}
