import path from "node:path";
import {
  captureCanonicalFixtureSources,
  directoryIdentity,
} from "./managed-full-compare-input-capture-canonical-fixture-sources";
import {
  assertCanonicalDirectory,
  type DirectoryIdentity,
  type FixtureSourcePin,
  type LanguageFixtureInventory,
  type LanguageName,
  type ManagedFullCompareRequest,
  type PinnedInputs,
} from "./managed-full-compare-input-output-root";
import { fileSha256 } from "./mermaid-pair-manifest";
import { physicalFileIdentity } from "./raster-comparison-binding";
import { sameRasterFileIdentity } from "./raster-production-binding";
import { RasterProductionSession } from "./raster-production-session";

export {
  captureCanonicalFixtureSources,
  validatePinnedInputs,
} from "./managed-full-compare-input-capture-canonical-fixture-sources";
export {
  assertManagedOutputRoot,
  type DirectoryIdentity,
  type FixtureSourcePin,
  type LanguageFixtureInventory,
  type LanguageName,
  type ManagedFullCompareRequest,
  managedFullCompareRequestSchema,
  type PinnedInputs,
  parseManagedFullCompareRequest,
} from "./managed-full-compare-input-output-root";
export function validateFreshInputState(
  request: ManagedFullCompareRequest,
  pins: PinnedInputs,
): void {
  for (const [filePath, expected] of pins.files) {
    if (!sameRasterFileIdentity(expected, physicalFileIdentity(filePath))) {
      throw new Error(`Input file identity changed: ${filePath}`);
    }
  }
  for (const [directoryPath, expected] of pins.directories) {
    if (!sameDirectoryIdentity(expected, directoryIdentity(directoryPath))) {
      throw new Error(`Input directory changed: ${directoryPath}`);
    }
  }
  if (fileSha256(request.sourceManifest.path) !== request.sourceManifest.sha256) {
    throw new Error("Expected source manifest changed during full comparison");
  }
}
export function validateLanguageInventory(
  request: ManagedFullCompareRequest,
  language: LanguageName,
  expectedSources: FixtureSourcePin[],
): LanguageFixtureInventory {
  const input = request.languages[language];
  const sourceRoot = path.join(request.repositoryRoot, "tests/fixtures/mermaid", language);
  if (input.fixtures !== sourceRoot) {
    throw new Error(`${language} fixture path must be the canonical repository source`);
  }
  assertCanonicalDirectory(input.fixtures, `${language} fixtures`);
  assertCanonicalDirectory(input.officialPairDirectory, `${language} official pairs`);
  const inventory = captureCanonicalFixtureSources(request.repositoryRoot, language);
  if (JSON.stringify(inventory.sources) !== JSON.stringify(expectedSources)) {
    throw new Error(`${language} fixture source hashes changed after initial pinning`);
  }
  const slugs = inventory.slugs;
  const official = RasterProductionSession.fromPinnedConfig(
    input.officialTemplate.path,
    input.officialTemplate.sha256,
  );
  if (
    official.options.role !== "official" ||
    JSON.stringify(official.options.inventory) !== JSON.stringify(slugs)
  ) {
    throw new Error(`${language} official template does not bind the exact fixture inventory`);
  }
  return inventory;
}
function sameDirectoryIdentity(left: DirectoryIdentity, right: DirectoryIdentity): boolean {
  return (
    left.path === right.path &&
    left.dev === right.dev &&
    left.ino === right.ino &&
    left.mode === right.mode &&
    left.mtimeNs === right.mtimeNs &&
    left.ctimeNs === right.ctimeNs
  );
}
