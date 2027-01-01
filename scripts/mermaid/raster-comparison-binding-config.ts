import fs from "node:fs";
import path from "node:path";
import { FixtureRepository } from "./diagram_update_fixtures";
import {
  assertPinnedInputsUnchanged,
  comparisonRoleConfig,
} from "./raster-comparison-binding-physical-file-identity";
import { RasterComparisonBinding } from "./raster-comparison-binding-raster-comparison-binding-private-repository";
import {
  absolute,
  type RasterRoleConfigInput,
} from "./raster-comparison-binding-role-config-input";
import { type RasterFileIdentity, rasterSha256 } from "./raster-production-binding";

interface RasterComparisonConfigInput {
  trustedRepositoryRoot: string;
  fixturesDir: string;
  configPath: string;
  official: RasterRoleConfigInput;
  candidate: RasterRoleConfigInput;
}
export function writeRasterComparisonConfig(input: RasterComparisonConfigInput) {
  const root = absolute(input.trustedRepositoryRoot);
  const configPath = absolute(input.configPath);
  const parent = path.dirname(configPath);
  if (fs.realpathSync(parent) !== parent || fs.existsSync(configPath))
    throw new Error("Raster comparison config requires a new canonical output path");
  const inventory = new FixtureRepository(absolute(input.fixturesDir))
    .list()
    .map((fixture) => fixture.slug);
  const pins = new Map<string, RasterFileIdentity>();
  const roles = {
    official: comparisonRoleConfig("official", input.official, inventory, root, pins),
    candidate: comparisonRoleConfig("candidate", input.candidate, inventory, root, pins),
  };
  const config = {
    schema: "katana-mermaid-trusted-raster-comparison-v1",
    diagnosticOnly: true,
    accepted: false,
    trustedRepositoryRoot: root,
    roles,
  };
  const bytes = Buffer.from(`${JSON.stringify(config)}\n`);
  fs.writeFileSync(configPath, bytes, { flag: "wx", mode: 0o600 });
  const sha256 = rasterSha256(bytes);
  const binding = RasterComparisonBinding.read(configPath, sha256, inventory);
  for (const role of ["official", "candidate"] as const)
    for (const slug of inventory)
      binding.readPairManifest(
        role,
        slug,
        path.join(input[role].pairDirectory, `${slug}.pair.json`),
      );
  binding.assertUnchanged();
  assertPinnedInputsUnchanged(pins);
  return { path: configPath, sha256, inventory };
}
