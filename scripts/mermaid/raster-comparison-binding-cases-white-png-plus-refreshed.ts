import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { RasterComparisonBinding } from "./raster-comparison-binding";
import { comparisonBuilderFixture } from "./raster-comparison-binding-fixture-builder";
import { hash } from "./raster-comparison-binding-fixture-parent";
import { fixture } from "./raster-comparison-binding-fixture-ture-directory-fs-mkdtemp-sync";
import { rasterSha256 } from "./raster-production-binding";
export function registerWhitePngPlusRefreshed(): void {
  test("config mutation cannot refresh its own externally supplied SHA", () => {
    const f = fixture();
    f.trustedConfig.roles.official.nonce = "replay";
    f.save();
    expect(() =>
      RasterComparisonBinding.read(f.configPath, f.originalExpectedSha, ["unit"]),
    ).toThrow("config SHA mismatch");
  });
  test("receipt replacement is rejected even while the external config stays fixed", () => {
    const f = fixture();
    fs.appendFileSync(f.trustedConfig.roles.official.receiptPath, " ");
    expect(() =>
      RasterComparisonBinding.read(f.configPath, f.originalExpectedSha, ["unit"]),
    ).toThrow("receipt SHA mismatch");
  });
  test("white PNG plus refreshed manifest cannot match original pinned output", () => {
    const f = fixture();
    const binding = RasterComparisonBinding.read(f.configPath, f.originalExpectedSha, ["unit"]);
    const changedPng = Buffer.from("white replacement"),
      original = f.pair("official");
    expect(() =>
      binding.verifyRole("official", [
        {
          ...original,
          png: changedPng,
          publishedPng: changedPng,
          manifest: { ...original.manifest, pngSha256: rasterSha256(changedPng) },
        },
      ]),
    ).toThrow("PNG differs");
  });
  test("missing real-process fields fail closed even under a new synthetic unit pin", () => {
    const f = fixture();
    const config: Partial<typeof f.trustedConfig.roles.official> = f.trustedConfig.roles.official;
    delete config.browserProcess;
    const expected = f.save();
    expect(() => RasterComparisonBinding.read(f.configPath, expected, ["unit"])).toThrow();
  });
  test("external browser ancestry and executable closure are mandatory", () => {
    for (const change of ["ancestry", "executable", "cleanup"] as const) {
      const f = fixture(),
        closure = f.trustedConfig.roles.official.browserProcess;
      if (change === "ancestry") {
        const parent = closure.parentChain[0];
        if (parent === undefined) throw new Error("Missing synthetic browser parent");
        parent.startIdentity = "unrelated";
      }
      if (change === "executable") closure.argv[0] = "/wrong/browser";
      if (change === "cleanup") closure.groupGone = false;
      expect(() => RasterComparisonBinding.read(f.configPath, f.save(), ["unit"])).toThrow();
    }
  });
  test("external inventory and capture observations cannot be silently taken from sidecar", () => {
    const f = fixture();
    const capture = f.trustedConfig.roles.official.observedCaptures[0];
    if (capture === undefined) throw new Error("Missing synthetic capture observation");
    capture.loadedSvgSha256 = hash("different input");
    expect(() => RasterComparisonBinding.read(f.configPath, f.save(), ["unit"])).toThrow(
      "capture observations differ",
    );
    const clean = fixture();
    expect(() =>
      RasterComparisonBinding.read(clean.configPath, clean.originalExpectedSha, ["extra", "unit"]),
    ).toThrow("inventory differs");
  });
  test("physical browser endpoint changed after capture is rejected", () => {
    const f = fixture();
    fs.appendFileSync(f.trustedConfig.roles.official.browserProcess.executable.path, "changed");
    expect(() =>
      RasterComparisonBinding.read(f.configPath, f.originalExpectedSha, ["unit"]),
    ).toThrow("physical endpoint differs");
  });
  test("official-only adapter rejects stale physical endpoints before candidate binding", () => {
    const f = comparisonBuilderFixture();
    const lock = f.f.trustedConfig.roles.official.observedEndpoints.find(
      (endpoint) => endpoint.kind === "lock",
    );
    if (lock === undefined) throw new Error("Missing synthetic lock endpoint");
    fs.appendFileSync(lock.end.path, "changed");
    expect(() =>
      RasterComparisonBinding.validateOfficialRole(
        f.input.trustedRepositoryRoot,
        f.input.official,
        ["unit"],
      ),
    ).toThrow("physical endpoint differs");
  });
  test("official-only adapter accepts the complete role and pair inventory", () => {
    const f = comparisonBuilderFixture();
    expect(() =>
      RasterComparisonBinding.validateOfficialRole(
        f.input.trustedRepositoryRoot,
        f.input.official,
        ["unit"],
      ),
    ).not.toThrow();
  });
  test("official-only adapter rejects a tampered official pair artifact before candidate binding", () => {
    const f = comparisonBuilderFixture();
    fs.unlinkSync(path.join(f.input.official.pairDirectory, "unit.pair.json"));
    expect(() =>
      RasterComparisonBinding.validateOfficialRole(
        f.input.trustedRepositoryRoot,
        f.input.official,
        ["unit"],
      ),
    ).toThrow();
  });
  test("official-only adapter rejects a tampered official loaded SVG digest before candidate binding", () => {
    const f = comparisonBuilderFixture();
    const receiptPath = f.input.official.receiptPath;
    const receipt = JSON.parse(fs.readFileSync(receiptPath, "utf8")) as {
      rows: Array<{ loadedSvgSha256: string }>;
    };
    const row = receipt.rows[0];
    if (row === undefined) throw new Error("Missing synthetic official SVG row");
    row.loadedSvgSha256 = "f".repeat(64);
    fs.writeFileSync(receiptPath, JSON.stringify(receipt));
    expect(() =>
      RasterComparisonBinding.validateOfficialRole(
        f.input.trustedRepositoryRoot,
        f.input.official,
        ["unit"],
      ),
    ).toThrow();
  });
}
