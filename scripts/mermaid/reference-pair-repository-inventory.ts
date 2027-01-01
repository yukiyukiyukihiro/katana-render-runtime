import fs from "node:fs";
import path from "node:path";
import { FixtureRepository } from "./diagram_update_fixtures";
import type { CliParsedOptions } from "./reference_compare_options";
import type { MermaidFixtureInventory } from "./reference-pair-repository-mermaid-fixture-inventory";
import { matchesGlob } from "./reference-pair-repository-strict-capture-context";
export function inventory(ctxOptions: CliParsedOptions): MermaidFixtureInventory {
  if (
    ctxOptions.referenceMode === "strictVendorOriginal" &&
    (ctxOptions.fixturesDir === undefined || ctxOptions.fixtureGlob === undefined)
  ) {
    throw new Error("Strict formal comparison requires explicit fixture directory and glob");
  }
  if (ctxOptions.fixturesDir !== undefined && ctxOptions.fixtureGlob !== undefined) {
    const fixtures = new FixtureRepository(ctxOptions.fixturesDir)
      .list()
      .filter((fixture) => matchesGlob(fixture.fileName, ctxOptions.fixtureGlob as string));
    if (fixtures.length === 0) {
      throw new Error("Mermaid fixture inventory is empty for the supplied directory and glob");
    }
    const skippedEmpty = fixtures
      .filter((fixture) => isEmptyFixture(fixture.originalFenceSource ?? ""))
      .map((fixture) => ({ slug: fixture.slug, reason: "empty Mermaid source" }));
    const expected = fixtures
      .filter((fixture) => !isEmptyFixture(fixture.originalFenceSource ?? ""))
      .map((fixture) => fixture.slug)
      .sort();
    return {
      contract: "explicit-fixture-directory-and-glob",
      expected,
      scored: expected,
      skippedEmpty,
    };
  }
  if (ctxOptions.fixturesDir !== undefined || ctxOptions.fixtureGlob !== undefined) {
    throw new Error("Mermaid full inventory requires both --fixtures-dir and --fixture-glob");
  }
  const expected = fs
    .readdirSync(ctxOptions.officialDir)
    .filter((fileName) => fileName.endsWith(".png"))
    .map((fileName) => path.basename(fileName, ".png"))
    .sort();
  return {
    contract: "observed-official-png-subset",
    expected,
    scored: expected,
    skippedEmpty: [],
  };
}
export function isEmptyFixture(source: string): boolean {
  return source.trim().length === 0;
}
