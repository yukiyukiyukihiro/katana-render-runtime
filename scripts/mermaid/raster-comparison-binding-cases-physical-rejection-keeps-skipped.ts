import { expect, spyOn, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { physicalFileIdentity, RasterComparisonBinding } from "./raster-comparison-binding";
import { physicalReadDiagnostic } from "./raster-comparison-binding-fixture-builder-cli-args";
import { hash, png } from "./raster-comparison-binding-fixture-parent";
import { rawViewportPair } from "./raster-comparison-binding-fixture-raw-viewport-pair";
import { fixture } from "./raster-comparison-binding-fixture-ture-directory-fs-mkdtemp-sync";
import type { JsonObject } from "./raster-json-input";
import { CliOptions } from "./reference_compare_options";
import { rawHtmlSvgViewBoxSize, svgViewBoxSize } from "./svg-viewbox-size";
export function registerPhysicalRejectionKeepsSkipped(): void {
  test("comparison input drift is rejected after initial read", () => {
    const f = fixture(),
      binding = RasterComparisonBinding.read(f.configPath, f.originalExpectedSha, ["unit"]);
    const input = path.join(f.directory, "published.png");
    fs.writeFileSync(input, png);
    binding.readObservedFile(input);
    fs.writeFileSync(input, "replacement");
    expect(() => binding.assertUnchanged()).toThrow("endpoint drift");
  });
  test("comparison config leaf inode replacement rejects unchanged bytes SHA size and mode", () => {
    const f = fixture(),
      binding = RasterComparisonBinding.read(f.configPath, f.originalExpectedSha, ["unit"]);
    const before = physicalFileIdentity(f.configPath),
      bytes = fs.readFileSync(f.configPath),
      replacement = `${f.configPath}.replacement`;
    fs.writeFileSync(replacement, bytes, { flag: "wx", mode: before.mode });
    fs.chmodSync(replacement, before.mode);
    fs.renameSync(replacement, f.configPath);
    const after = physicalFileIdentity(f.configPath);
    expect(fs.readFileSync(f.configPath)).toEqual(bytes);
    expect({ ...after, ino: before.ino }).toEqual(before);
    expect(after.ino).not.toBe(before.ino);
    expect(() => binding.readObservedFile(f.configPath)).toThrow("input changed");
    expect(() => binding.assertUnchanged()).toThrow("endpoint drift");
  });
  test("symlink and directory inputs cannot stand in for pinned regular files", () => {
    const f = fixture(),
      symlink = path.join(f.directory, "symlink");
    fs.symlinkSync(f.configPath, symlink);
    expect(() => physicalFileIdentity(symlink)).toThrow("regular file");
    expect(() => physicalFileIdentity(f.directory)).toThrow("regular file");
  });
  test("physical read rejection reports short bytes and evaluated stamps", () => {
    const f = fixture();
    const filePath = path.join(f.directory, "short-read");
    fs.writeFileSync(filePath, "abcd");
    const read = spyOn(fs, "readFileSync").mockReturnValueOnce(Buffer.from("ab"));
    try {
      const details = physicalReadDiagnostic(filePath);
      expect(details.bytesLength).toBe(2);
      expect(details.expectedSize).toBe("4");
      expect(details.canonicalBefore).toBe(fs.realpathSync(filePath));
      expect(details.canonicalAfter).toBe(details.canonicalBefore);
      expect(details.fdAfter).toEqual(details.before);
      expect(details.after).toEqual(details.before);
    } finally {
      read.mockRestore();
    }
  });
  test("physical read rejection keeps skipped canonical observation null", () => {
    const f = fixture();
    const filePath = path.join(f.directory, "changed-fd");
    fs.writeFileSync(filePath, "abcd");
    const original = fs.statSync(filePath, { bigint: true });
    const changed = Object.create(original) as fs.BigIntStats;
    Object.defineProperty(changed, "size", { value: original.size + 1n });
    const stat = spyOn(fs, "fstatSync").mockReturnValueOnce(original).mockReturnValueOnce(changed);
    try {
      const details = physicalReadDiagnostic(filePath);
      expect(details.canonicalAfter).toBeNull();
      expect(details.fdAfter).toMatchObject({ size: 5 });
      expect(details.bytesLength).toBe(4);
      expect(details.expectedSize).toBe("4");
    } finally {
      stat.mockRestore();
    }
  });
  test("strict CLI requires a caller-supplied path and SHA together", () => {
    expect(() => CliOptions.parse([])).toThrow("externally pinned");
    expect(() => CliOptions.parse(["--raster-binding-config", "/trusted/config.json"])).toThrow(
      "supplied together",
    );
    expect(() => CliOptions.parse(["--raster-binding-config-sha", hash("config")])).toThrow(
      "supplied together",
    );
    const options = CliOptions.parse([
      "--raster-binding-config",
      "/trusted/config.json",
      "--raster-binding-config-sha",
      hash("config"),
    ]);
    expect(options.rasterBindingConfigSha256).toBe(hash("config"));
  });
  test("manifest-only metadata replacement is rejected against external whole-file pin", () => {
    const f = fixture(),
      binding = RasterComparisonBinding.read(f.configPath, f.originalExpectedSha, ["unit"]);
    const file = path.join(f.directory, "official.pair.json");
    const manifest = JSON.parse(fs.readFileSync(file, "utf8")) as JsonObject;
    manifest.runtimeAssets = [];
    fs.writeFileSync(file, JSON.stringify(manifest));
    expect(() => binding.readPairManifest("official", "unit", file)).toThrow(
      "pair manifest differs",
    );
  });
  test("new viewport policy binds each verified raw SVG while allowing role dimensions to differ", () => {
    const f = fixture();
    const official = rawViewportPair(
      f,
      "official",
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100.2 80"/>',
      { width: 125, height: 104 },
    );
    const candidate = rawViewportPair(
      f,
      "candidate",
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 90"/>',
      { width: 144, height: 114 },
    );
    const binding = RasterComparisonBinding.read(f.configPath, f.save(), ["unit"]);
    expect(() => binding.verifyRole("official", [official])).not.toThrow();
    expect(() => binding.verifyRole("candidate", [candidate])).not.toThrow();
  });
  test("raw HTML viewport accepts Kanban xlink while native XML stays strict", () => {
    const raw =
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 80"><a xlink:href="https://github.com/mermaid-js/mermaid/issues/2038"><text>issue</text></a></svg>';
    const f = fixture();
    const pair = rawViewportPair(f, "official", raw, { width: 124, height: 104 });
    const binding = RasterComparisonBinding.read(f.configPath, f.save(), ["unit"]);
    expect(() => binding.verifyRole("official", [pair])).not.toThrow();
    expect(() => svgViewBoxSize(raw)).toThrow();
    expect(rawHtmlSvgViewBoxSize(` \n<!-- comment -->${raw} `)).toEqual({ width: 100, height: 80 });
  });
}
