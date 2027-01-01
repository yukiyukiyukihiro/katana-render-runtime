import type { RasterRole } from "./raster-production-binding";
import { writeRasterSessionConfig } from "./raster-production-session-candidate-config";
import { writeInitialOfficialRasterSessionConfig } from "./raster-production-session-initial-official-config";
import type {
  OfficialRasterSessionSeedInput,
  RasterSessionConfigInput,
} from "./raster-production-session-official-seed-input";

export {
  writeCandidateRasterSessionConfig,
  writeOfficialRasterSessionConfig,
} from "./raster-production-session-candidate-config";
export { writeInitialOfficialRasterSessionConfig } from "./raster-production-session-initial-official-config";
export type { OfficialRasterSessionSeedInput } from "./raster-production-session-official-seed-input";
export {
  assertScreenshotPublishedBytes,
  type RasterProductionSessionOptions,
} from "./raster-production-session-options";
export { RasterProductionSession } from "./raster-production-session-raster-production-session-static-pinned";

function parseRasterConfigCli(args: string[]): RasterSessionConfigInput & { role: RasterRole } {
  const allowed = new Set([
    "--template",
    "--template-sha256",
    "--fixtures",
    "--attempt",
    "--output",
    "--config",
    "--role",
  ]);
  const values = new Map<string, string>();
  for (let index = 0; index < args.length; index += 2) {
    const name = args[index];
    const value = args[index + 1];
    if (
      !name?.startsWith("--") ||
      !allowed.has(name) ||
      value === undefined ||
      value.startsWith("--")
    ) {
      throw new Error("Raster config CLI accepts only the supported named values");
    }
    if (values.has(name)) throw new Error(`Duplicate ${name}`);
    values.set(name, value);
  }
  const hasRole = values.has("--role");
  if (values.size !== 6 + Number(hasRole)) {
    throw new Error("Raster config CLI requires all six named values and optional --role");
  }
  const role = values.get("--role") ?? "candidate";
  if (role !== "official" && role !== "candidate") {
    throw new Error("Raster config role must be official or candidate");
  }
  const value = (name: string) => {
    const result = values.get(name);
    if (result === undefined) throw new Error(`Missing ${name}`);
    return result;
  };
  return {
    templateConfigPath: value("--template"),
    templateConfigSha256: value("--template-sha256"),
    fixturesDir: value("--fixtures"),
    attempt: value("--attempt"),
    outputDir: value("--output"),
    configPath: value("--config"),
    role,
  };
}
type OfficialRasterSessionSeedCliInput = Pick<
  OfficialRasterSessionSeedInput,
  "seedOptionsPath" | "fixturesDir" | "attempt" | "outputDir" | "configPath"
>;
function parseOfficialRasterSeedCli(args: string[]): OfficialRasterSessionSeedCliInput {
  const allowed = new Set(["--seed-options", "--fixtures", "--attempt", "--output", "--config"]),
    values = new Map<string, string>();
  for (let index = 0; index < args.length; index += 2) {
    const name = args[index],
      value = args[index + 1];
    if (
      !name?.startsWith("--") ||
      !allowed.has(name) ||
      value === undefined ||
      value.startsWith("--")
    ) {
      throw new Error("Official raster seed CLI accepts only supported named values");
    }
    if (values.has(name)) throw new Error(`Duplicate ${name}`);
    values.set(name, value);
  }
  if (values.size !== allowed.size) {
    throw new Error("Official raster seed CLI requires all five named values");
  }
  const value = (name: string) => {
    const result = values.get(name);
    if (result === undefined) throw new Error(`Missing ${name}`);
    return result;
  };
  return {
    seedOptionsPath: value("--seed-options"),
    fixturesDir: value("--fixtures"),
    attempt: value("--attempt"),
    outputDir: value("--output"),
    configPath: value("--config"),
  };
}
if (import.meta.main) {
  const args = process.argv.slice(2);
  if (args.length === 1 && args[0] === "--help") {
    console.log(
      "Usage: bun run scripts/mermaid/raster-production-session.ts --template PATH --template-sha256 SHA --fixtures DIR --attempt DIR --output DIR --config PATH [--role official|candidate]\n       bun run scripts/mermaid/raster-production-session.ts --seed-official --seed-options PATH --fixtures DIR --attempt DIR --output DIR --config PATH",
    );
  } else {
    try {
      const result =
        args[0] === "--seed-official"
          ? (() => {
              const input = parseOfficialRasterSeedCli(args.slice(1));
              return writeInitialOfficialRasterSessionConfig(input);
            })()
          : (() => {
              const input = parseRasterConfigCli(args),
                { role, ...configInput } = input;
              return writeRasterSessionConfig(configInput, role);
            })();
      process.stdout.write(`${JSON.stringify(result)}\n`);
    } catch (error) {
      console.error(error instanceof Error ? error.message : String(error));
      process.exitCode = 1;
    }
  }
}
