import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import { FixtureRepository } from "./diagram_update_fixtures";
import type { verifyMermaidPair } from "./mermaid-pair-manifest";
import {
  requireNativeRenderInventory,
  type VerifiedNativeRenderBinding,
} from "./native-render-provenance";
import { RasterComparisonBinding } from "./raster-comparison-binding";
import type { CliParsedOptions } from "./reference_compare_options";
import { inventory, isEmptyFixture } from "./reference-pair-repository-inventory";
import {
  assertExactPairInventory,
  buildPair,
  type MermaidFixtureInventory,
  type ReferencePair,
} from "./reference-pair-repository-mermaid-fixture-inventory";
import { readRasterObservation } from "./reference-pair-repository-raster-observation";
import { matchesGlob, validatePair } from "./reference-pair-repository-strict-capture-context";

export type {
  MermaidFixtureInventory,
  ReferencePair,
} from "./reference-pair-repository-mermaid-fixture-inventory";
export { validateStrictCaptureContext } from "./reference-pair-repository-strict-capture-context";
export { validateStrictOfficialSourceProvenance } from "./reference-pair-repository-strict-official-source-provenance";
export class ReferencePairRepository {
  private nativeBindings = new Map<string, VerifiedNativeRenderBinding>();
  private rasterBinding: RasterComparisonBinding | null = null;
  private rasterInventory: string[] = [];

  constructor(private options: CliParsedOptions) {}

  list(inventory = this.inventory()): ReferencePair[] {
    if (this.options.referenceMode === "strictVendorOriginal") {
      assertExactPairInventory(this.options.officialDir, inventory.expected, "official");
      assertExactPairInventory(this.options.katanaDir, inventory.expected, "candidate");
      this.loadNativeBindings(inventory.expected);
    }
    const pairs = inventory.expected.map((slug) => buildPair(this.options, `${slug}.png`));
    const verified = pairs.map((pair) => validatePair(this.options, this.nativeBindings, pair));
    if (this.options.referenceMode === "strictVendorOriginal") {
      this.validateRasterProduction(inventory.expected, verified);
    }
    if (pairs.length === 0) throw new Error("Mermaid comparison has no expected nonempty fixtures");
    return pairs;
  }

  assertRasterInputsUnchanged() {
    if (this.options.referenceMode !== "strictVendorOriginal") return;
    if (this.rasterBinding === null) throw new Error("Strict raster binding was not verified");
    this.rasterBinding.assertUnchanged();
    if (!isDeepStrictEqual(inventory(this.options).expected, this.rasterInventory)) {
      throw new Error("Strict raster source inventory changed during comparison");
    }
    assertExactPairInventory(this.options.officialDir, this.rasterInventory, "official");
    assertExactPairInventory(this.options.katanaDir, this.rasterInventory, "candidate");
  }

  private validateRasterProduction(
    inventory: string[],
    verified: Array<{
      official: ReturnType<typeof verifyMermaidPair>;
      candidate: ReturnType<typeof verifyMermaidPair>;
    }>,
  ) {
    const configPath = this.options.rasterBindingConfigPath;
    const configSha256 = this.options.rasterBindingConfigSha256;
    if (configPath === undefined || configSha256 === undefined) {
      throw new Error("Strict comparison has no externally pinned raster production bindings");
    }
    for (const directory of [
      this.options.officialDir,
      this.options.katanaDir,
      this.options.katanaSvgDir ?? this.options.katanaDir,
    ]) {
      const relative = path.relative(fs.realpathSync(directory), fs.realpathSync(configPath));
      if (
        relative === "" ||
        (!relative.startsWith(`..${path.sep}`) && relative !== ".." && !path.isAbsolute(relative))
      ) {
        throw new Error(
          "Trusted raster comparison config must be outside producer output directories",
        );
      }
    }
    const binding = RasterComparisonBinding.read(configPath, configSha256, inventory);
    binding.requireRepositoryRoot(fs.realpathSync(process.cwd()));
    const svgDirectory = this.options.katanaSvgDir ?? this.options.katanaDir;
    binding.readObservedFile(path.join(svgDirectory, "render-bindings.json"));
    for (const role of ["official", "candidate"] as const) {
      const directory = role === "official" ? this.options.officialDir : this.options.katanaDir;
      const observations = inventory.map((slug, index) =>
        readRasterObservation(
          this.options,
          binding,
          role,
          slug,
          verified[index]?.[role],
          directory,
          svgDirectory,
        ),
      );
      binding.verifyRole(role, observations);
    }
    this.rasterBinding = binding;
    this.rasterInventory = [...inventory];
    this.assertRasterInputsUnchanged();
  }
  inventory(): MermaidFixtureInventory {
    return inventory(this.options);
  }

  private loadNativeBindings(expected: string[]) {
    if (this.options.fixturesDir === undefined || this.options.fixtureGlob === undefined) {
      throw new Error("Strict native render binding requires explicit fixture inventory");
    }
    const fixtureRepository = new FixtureRepository(this.options.fixturesDir);
    const fixtures = fixtureRepository
      .list()
      .filter((fixture) => matchesGlob(fixture.fileName, this.options.fixtureGlob ?? ""));
    const expectedFromSource = fixtures
      .filter((fixture) => !isEmptyFixture(fixture.originalFenceSource ?? ""))
      .map((fixture) => fixture.slug)
      .sort();
    if (JSON.stringify(expectedFromSource) !== JSON.stringify([...expected].sort())) {
      throw new Error("Strict native render inventory differs from the source fixture inventory");
    }
    const svgDirectory = this.options.katanaSvgDir ?? this.options.katanaDir;
    this.nativeBindings = requireNativeRenderInventory(
      path.join(svgDirectory, "render-bindings.json"),
      fixtures,
      svgDirectory,
    );
  }
}
