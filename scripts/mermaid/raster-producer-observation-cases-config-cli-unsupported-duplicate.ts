import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { closeCaptureObservation } from "./raster-capture-observation";
import {
  captureSample,
  loadedSample,
  rawSvg,
} from "./raster-producer-observation-fixture-mutate-process-sample";
import { sessionFixture } from "./raster-producer-observation-fixture-session";
import { rasterSha256 } from "./raster-production-binding";
import {
  RasterProductionSession,
  writeCandidateRasterSessionConfig,
} from "./raster-production-session";
export function registerConfigCliUnsupportedDuplicate(): void {
  test("raster config CLI rejects unsupported and duplicate options before reading inputs", () => {
    const script = path.join(import.meta.dir, "raster-production-session.ts"),
      base = [
        "--template",
        "missing",
        "--template-sha256",
        "missing",
        "--fixtures",
        "missing",
        "--attempt",
        "missing",
        "--output",
        "missing",
        "--config",
        "missing",
      ],
      unsupported = Bun.spawnSync(["bun", script, ...base, "--unknown", "value"]),
      unsupportedRole = Bun.spawnSync(["bun", script, ...base, "--role", "other"]),
      duplicate = Bun.spawnSync([
        "bun",
        script,
        ...base,
        "--role",
        "official",
        "--role",
        "candidate",
      ]);
    expect(unsupported.exitCode).toBe(1);
    expect(unsupported.stderr.toString()).toContain("supported named values");
    expect(unsupportedRole.exitCode).toBe(1);
    expect(unsupportedRole.stderr.toString()).toContain("role must be official or candidate");
    expect(duplicate.exitCode).toBe(1);
    expect(duplicate.stderr.toString()).toContain("Duplicate --role");
  });
  test("candidate session config rejects stale templates and nonfresh output paths", () => {
    const f = sessionFixture(),
      fixturesDir = path.join(f.directory, "fixtures");
    fs.mkdirSync(fixturesDir);
    fs.writeFileSync(path.join(fixturesDir, "one.md"), "# One\n\n```mermaid\nclassDiagram\n```\n");
    const attempt = path.join(f.directory, "candidate-attempt"),
      outputDir = path.join(f.directory, "candidate-output");
    fs.mkdirSync(attempt);
    fs.mkdirSync(outputDir);
    const input = {
      templateConfigPath: f.configPath,
      templateConfigSha256: f.save(),
      fixturesDir,
      attempt,
      outputDir,
      configPath: path.join(f.directory, "candidate-session.json"),
    };
    expect(() =>
      writeCandidateRasterSessionConfig({ ...input, templateConfigSha256: "0".repeat(64) }),
    ).toThrow("config SHA");
    fs.writeFileSync(path.join(outputDir, "stale"), "old output");
    expect(() => writeCandidateRasterSessionConfig(input)).toThrow("fresh and empty");
  });
  test("producer cannot read its orchestration config from the output it controls", () => {
    const f = sessionFixture(),
      configPath = path.join(f.outputDir, "self-input.json"),
      bytes = Buffer.from(JSON.stringify(f.config));
    fs.writeFileSync(configPath, bytes);
    expect(() => RasterProductionSession.fromPinnedConfig(configPath, rasterSha256(bytes))).toThrow(
      "outside producer output",
    );
  });
  // IR-R4-P1-02: 代入後の最初の観測から別SVGが安定していてもexpected inputとの相違を拒否する。
  test("wrong stable SVG from the first capture observation cannot authenticate itself", () => {
    const before = { ...captureSample(), svgHtml: "different wrong SVG" },
      after = structuredClone(before);
    expect(() => closeCaptureObservation(rawSvg, loadedSample(), before, after)).toThrow(
      "expected parsed input",
    );
    const loaded = { ...loadedSample(), assignedSvgSerialization: before.svgHtml };
    expect(() => closeCaptureObservation(rawSvg, loaded, before, after)).toThrow(
      "input/DOM binding",
    );
  });
  test("expected and assigned DOM are separate observations, including parser normalization", () => {
    const loaded = {
      ...loadedSample(),
      expectedSvgSerialization: '<svg width="1"></svg>',
      assignedSvgSerialization: '<svg width="1"></svg>',
    };
    const before = { ...captureSample(), svgHtml: loaded.expectedSvgSerialization };
    expect(() => closeCaptureObservation(rawSvg, loaded, before, before)).not.toThrow();
    expect(() =>
      closeCaptureObservation(
        rawSvg,
        { ...loaded, assignedSvgSerialization: '<svg width="2"></svg>' },
        before,
        before,
      ),
    ).toThrow();
  });
  test("SVG mutation before or after screenshot rejects instead of becoming a resize claim", () => {
    const original = captureSample();
    for (const point of ["before", "after"] as const) {
      const before = structuredClone(original),
        after = structuredClone(original);
      (point === "before" ? before : after).svgHtml = "wrong SVG";
      expect(() => closeCaptureObservation(rawSvg, loadedSample(), before, after)).toThrow(
        "expected parsed input",
      );
    }
  });
}
