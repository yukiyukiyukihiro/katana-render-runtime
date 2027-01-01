import fs from "node:fs";
import path from "node:path";
import { type Fixture, FixtureRepository } from "./diagram_update_fixtures";
import { fileSha256 } from "./mermaid-pair-manifest";
import { canonicalRegularFile, verifyNativeBuildReceipt } from "./native-build-receipt";
import { captureCodePins } from "./native-render-provenance-argv";
import {
  assertDirectoryWithoutSymlink,
  assertRegularFile,
} from "./native-render-provenance-inventory";
import { assertFreshDirectory, matchesGlob } from "./native-render-provenance-options";
import type { Options } from "./native-render-provenance-row";
export function prepareRender(input: Options) {
  assertDirectoryWithoutSymlink(input.fixturesDir, "native renderer fixture directory");
  assertFreshDirectory(input.outputDir);
  assertRegularFile(input.binary, "native renderer binary");
  assertRegularFile(input.runtime, "native Mermaid runtime");
  if (
    input.binary !== fs.realpathSync(input.binary) ||
    input.runtime !== fs.realpathSync(input.runtime)
  ) {
    throw new Error("Native render binary and runtime paths must be canonical");
  }
  const build = verifyNativeBuildReceipt(input.buildReceipt, input.binary, input.runtime);
  if (input.binary !== build.binaryPath) {
    throw new Error("Native render executable differs from the validated build binary");
  }
  const beforeCodePins = captureCodePins();
  const sourceParserPath = path.resolve("crates/katana-render-runtime-cli/src/diagram_source.rs");
  if (!build.sourceFiles.some((item) => item.path === sourceParserPath)) {
    throw new Error("Native build source manifest does not include the Mermaid source parser");
  }
  const fixtures = new FixtureRepository(input.fixturesDir)
    .list()
    .filter((fixture) => matchesGlob(fixture.fileName, input.fixtureGlob));
  validateFixtures(fixtures);
  return {
    build,
    beforeCodePins,
    sourceParserPath,
    sourceParserSha256: fileSha256(sourceParserPath),
    fixtures,
  };
}
function validateFixtures(fixtures: Fixture[]) {
  if (fixtures.length === 0) throw new Error("Native renderer fixture inventory is empty");
  const slugs = fixtures.map((fixture) => fixture.slug);
  if (new Set(slugs).size !== slugs.length) {
    throw new Error("Native renderer fixture slugs are not unique");
  }
  for (const fixture of fixtures) {
    assertRegularFile(fixture.filePath, `fixture source ${fixture.slug}`);
    if (
      (fixture.originalFenceSource ?? "").trim() !== "" &&
      fixture.canonicalSource === undefined
    ) {
      throw new Error(`Canonical Mermaid source is missing for ${fixture.slug}`);
    }
  }
}
export function safeFileSha256(filePath: string): string | null {
  try {
    canonicalRegularFile(filePath, "native render artifact");
    return fileSha256(filePath);
  } catch {
    return null;
  }
}
