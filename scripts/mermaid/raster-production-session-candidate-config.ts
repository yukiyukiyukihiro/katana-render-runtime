import { randomUUID } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import { FixtureRepository } from "./diagram_update_fixtures";
import { physicalFileIdentity } from "./raster-comparison-binding";
import type { JsonInput } from "./raster-json-input";
import { type RasterRole, rasterSha256 } from "./raster-production-binding";
import {
  parseRasterSessionEndpoints,
  sessionAbsolute,
  sessionObject,
} from "./raster-production-session-config";
import type { RasterSessionConfigInput } from "./raster-production-session-official-seed-input";
import type { RasterProductionSessionOptions } from "./raster-production-session-options";
import { RasterProductionSession } from "./raster-production-session-raster-production-session-static-pinned";
export function writeCandidateRasterSessionConfig(input: RasterSessionConfigInput) {
  return writeRasterSessionConfig(input, "candidate");
}
export function writeOfficialRasterSessionConfig(input: RasterSessionConfigInput) {
  return writeRasterSessionConfig(input, "official");
}
export function readOfficialRasterSessionSeedOptions(seedOptionsPath: string) {
  const configPath = sessionAbsolute(seedOptionsPath),
    before = physicalFileIdentity(configPath),
    bytes = fs.readFileSync(configPath),
    after = physicalFileIdentity(configPath);
  if (before.sha256 !== rasterSha256(bytes) || !isDeepStrictEqual(before, after)) {
    throw new Error("Raster seed options changed while reading");
  }
  const root = sessionObject(JSON.parse(bytes.toString("utf8")) as JsonInput, [
    "schema",
    "observerPython",
    "endpoints",
  ]);
  if (root.schema !== "katana-mermaid-raster-session-seed-v1") {
    throw new Error("Unsupported raster session seed schema");
  }
  return {
    observerPython: sessionAbsolute(root.observerPython),
    seedOptionsIdentity: after,
    endpoints: parseRasterSessionEndpoints(root.endpoints),
  };
}
export function writeRasterSessionConfig(input: RasterSessionConfigInput, role: RasterRole) {
  const template = RasterProductionSession.fromPinnedConfig(
    input.templateConfigPath,
    input.templateConfigSha256,
  );
  if (template.options.role !== "official") {
    throw new Error("Raster config template must be an externally pinned official session");
  }
  const options = rasterSessionOptions(input, template.options, role);
  new RasterProductionSession(options);
  return writeAndVerifyRasterConfig(input.configPath, options);
}
export function rasterSessionOptions(
  input: Pick<RasterSessionConfigInput, "fixturesDir" | "attempt" | "outputDir" | "configPath">,
  template: Pick<RasterProductionSessionOptions, "observerPython" | "endpoints">,
  role: RasterRole,
) {
  const fixturesDir = canonicalDirectory(input.fixturesDir),
    attempt = emptyCanonicalDirectory(input.attempt),
    outputDir = emptyCanonicalDirectory(input.outputDir),
    configPath = newFilePath(input.configPath);
  if (
    inside(attempt, outputDir) ||
    inside(outputDir, attempt) ||
    inside(configPath, attempt) ||
    inside(configPath, outputDir)
  ) {
    throw new Error("Raster config, attempt and output paths must remain separate");
  }
  const inventory = new FixtureRepository(fixturesDir)
    .list()
    .filter((fixture) => (fixture.originalFenceSource ?? "").trim() !== "")
    .map((fixture) => fixture.slug);
  if (inventory.length === 0 || new Set(inventory).size !== inventory.length) {
    throw new Error("Candidate fixture inventory must be nonempty and unique");
  }
  return {
    ...template,
    role,
    attempt,
    outputDir,
    nonce: randomUUID(),
    inventory,
  };
}
export function writeAndVerifyRasterConfig(
  configFile: string,
  options: RasterProductionSession["options"],
) {
  const configPath = newFilePath(configFile);
  const config = {
    schema: "katana-mermaid-raster-producer-input-v1",
    diagnosticOnly: true,
    accepted: false,
    ...options,
  };
  const bytes = Buffer.from(`${JSON.stringify(config)}\n`);
  fs.writeFileSync(configPath, bytes, { flag: "wx", mode: 0o600 });
  const sha256 = rasterSha256(bytes);
  RasterProductionSession.fromPinnedConfig(configPath, sha256);
  return { path: configPath, sha256, inventory: options.inventory, role: options.role };
}
function canonicalDirectory(value: string) {
  if (!path.isAbsolute(value) || path.resolve(value) !== value) {
    throw new Error("Raster config paths must be absolute and normalized");
  }
  const real = fs.realpathSync(value),
    stat = fs.lstatSync(value);
  if (!stat.isDirectory() || stat.isSymbolicLink() || real !== value) {
    throw new Error("Raster config path must be a canonical directory");
  }
  return real;
}
function emptyCanonicalDirectory(value: string) {
  const directory = canonicalDirectory(value);
  if (fs.readdirSync(directory).length !== 0) {
    throw new Error("Raster attempt/output directories must be fresh and empty");
  }
  return directory;
}
export function newFilePath(value: string) {
  if (!path.isAbsolute(value) || path.resolve(value) !== value) {
    throw new Error("Raster config output path must be absolute and normalized");
  }
  const parent = path.dirname(value);
  if (fs.realpathSync(parent) !== parent || fs.existsSync(value)) {
    throw new Error("Raster config output must be a new file in a canonical directory");
  }
  return value;
}
function inside(filePath: string, directory: string) {
  const relative = path.relative(directory, filePath);
  return (
    relative === "" ||
    (!relative.startsWith(`..${path.sep}`) && relative !== ".." && !path.isAbsolute(relative))
  );
}
