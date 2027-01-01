import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { prepareNestedRuntimeAsset } from "./raster_binding_test_fixtures";
import { physicalFileIdentity, RasterComparisonBinding } from "./raster-comparison-binding";
import { fixtureRoot } from "./raster-comparison-binding-fixture-parent";
import {
  contextMutations,
  rawViewportPair,
  repinSyntheticCapture,
} from "./raster-comparison-binding-fixture-raw-viewport-pair";
import { fixture } from "./raster-comparison-binding-fixture-ture-directory-fs-mkdtemp-sync";
import { rawHtmlSvgViewBoxSize } from "./svg-viewbox-size";
export function registerExistingRelativeRuntimeAssets(): void {
  for (const [label, raw] of [
    ["multiple roots", '<svg viewBox="0 0 1 1"></svg><svg viewBox="0 0 1 1"></svg>'],
    ["text beside root", 'unexpected<svg viewBox="0 0 1 1"></svg>'],
    ["non SVG root", '<div viewBox="0 0 1 1"></div>'],
    ["foreign namespace", '<math><svg viewBox="0 0 1 1"></svg></math>'],
    ["incorrect SVG declaration", '<svg xmlns="urn:wrong" viewBox="0 0 1 1"></svg>'],
  ] as const) {
    test(`raw HTML viewport rejects ${label}`, () => {
      expect(() => rawHtmlSvgViewBoxSize(raw)).toThrow();
    });
  }
  for (const [rawSvg, error] of [
    ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 80"/>', "Raw SVG viewport differs"],
    ['<svg xmlns="http://www.w3.org/2000/svg"/>', "Raw SVG viewBox missing"],
    ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 0 80"/>', "invalid SVG viewBox"],
  ] as const) {
    test(`new viewport policy rejects inconsistent or absent raw geometry: ${rawSvg}`, () => {
      const f = fixture();
      const pair = rawViewportPair(f, "official", rawSvg, { width: 125, height: 104 });
      const binding = RasterComparisonBinding.read(f.configPath, f.save(), ["unit"]);
      expect(() => binding.verifyRole("official", [pair])).toThrow(error);
    });
  }
  for (const mutation of contextMutations) {
    test(`truthfully pinned ${mutation.name} mismatch rejects one role and both roles`, () => {
      for (const roles of [["candidate"], ["official", "candidate"]] as const) {
        const f = fixture();
        const changed = roles.map((role) =>
          repinSyntheticCapture(f, role, mutation.change(f.pair(role).capture)),
        );
        const binding = RasterComparisonBinding.read(f.configPath, f.save(), ["unit"]);
        for (const pair of changed) {
          expect(() => binding.verifyRole(pair.role, [pair])).toThrow(
            "context differs from manifest config",
          );
        }
      }
    });
  }
  test("both declared and actual conditions may match per role but cross-role mismatch rejects", () => {
    const f = fixture(),
      original = f.pair("candidate");
    const declared = { ...f.config, theme: "light" };
    const changed = repinSyntheticCapture(
      f,
      "candidate",
      { ...original.capture, theme: "light" },
      declared,
    );
    const binding = RasterComparisonBinding.read(f.configPath, f.save(), ["unit"]);
    binding.verifyRole("official", [f.pair("official")]);
    expect(() => binding.verifyRole("candidate", [changed])).toThrow(
      "role capture context mismatch",
    );
  });
  test("existing relative runtime assets resolve only within externally pinned canonical repository root", () => {
    const f = fixture(),
      nested = path.join(f.directory, "scripts");
    fs.mkdirSync(nested);
    const file = path.join(nested, "runtime.js");
    fs.writeFileSync(file, "unit runtime");
    const binding = RasterComparisonBinding.read(f.configPath, f.originalExpectedSha, ["unit"]);
    binding.requireRepositoryRoot(f.directory);
    expect(() => binding.requireRepositoryRoot(nested)).toThrow("anchor differs");
    expect(binding.resolveRuntimeAsset("scripts/runtime.js")).toBe(file);
    expect(binding.readObservedFile(binding.resolveRuntimeAsset("scripts/runtime.js"))).toEqual(
      Buffer.from("unit runtime"),
    );
    for (const relative of [
      "../runtime.js",
      "scripts/../runtime.js",
      "./scripts/runtime.js",
      "scripts//runtime.js",
    ]) {
      expect(() => binding.resolveRuntimeAsset(relative)).toThrow();
    }
    const alias = path.join(f.directory, "alias");
    fs.symlinkSync(nested, alias);
    expect(() => binding.resolveRuntimeAsset("alias/runtime.js")).toThrow(
      "trusted canonical repository root",
    );
  });
  test("trusted repository root cannot be a symlink alias even under an explicitly supplied synthetic pin", () => {
    const f = fixture(),
      alias = path.join(f.directory, "root-alias");
    fs.symlinkSync(f.directory, alias);
    f.trustedConfig.trustedRepositoryRoot = alias;
    expect(() => RasterComparisonBinding.read(f.configPath, f.save(), ["unit"])).toThrow(
      "canonical directory",
    );
  });
  test("preserves the exact macOS font inode when ArialHB is available", () => {
    const fontPath = "/System/Library/Fonts/ArialHB.ttc";
    if (!fs.existsSync(fontPath)) return;
    const identity = physicalFileIdentity(fontPath);
    const exact = fs.statSync(fontPath, { bigint: true });
    expect(identity.dev).toBe(exact.dev.toString());
    expect(identity.ino).toBe(exact.ino.toString());
  });
  // 独立IR-R4-P1-01のpath解決→祖先symlink差替→actual読取を、実FSだけで再現する。
  test("resolved relative asset cannot rebaseline an outside target through an ancestor swap", () => {
    const f = fixture(),
      nested = path.join(f.directory, "scripts"),
      outside = fs.mkdtempSync(path.join(fixtureRoot as string, "outside-"));
    fs.mkdirSync(nested);
    fs.writeFileSync(path.join(nested, "runtime.js"), "same bytes");
    fs.writeFileSync(path.join(outside, "runtime.js"), "same bytes");
    const binding = RasterComparisonBinding.read(f.configPath, f.originalExpectedSha, ["unit"]);
    const resolved = binding.resolveRuntimeAsset("scripts/runtime.js");
    fs.renameSync(nested, `${nested}-saved`);
    fs.symlinkSync(outside, nested);
    expect(() => binding.readObservedFile(resolved)).toThrow("trusted canonical repository root");
  });
  test("relative asset ancestors stay closed at final validation even when bytes and leaf inode match", () => {
    const { binding, nested } = prepareNestedRuntimeAsset(fixture());
    binding.readObservedFile(binding.resolveRuntimeAsset("scripts/runtime.js"));
    fs.renameSync(nested, `${nested}-saved`);
    fs.mkdirSync(nested);
    fs.linkSync(path.join(`${nested}-saved`, "runtime.js"), path.join(nested, "runtime.js"));
    expect(() => binding.assertUnchanged()).toThrow("boundary changed");
  });
  test("ancestor alias inserted after a valid read fails final closure", () => {
    const { binding, nested } = prepareNestedRuntimeAsset(fixture());
    binding.readObservedFile(binding.resolveRuntimeAsset("scripts/runtime.js"));
    fs.renameSync(nested, `${nested}-saved`);
    fs.symlinkSync(`${nested}-saved`, nested);
    expect(() => binding.assertUnchanged()).toThrow("trusted canonical repository root");
  });
}
