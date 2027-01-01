import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { sha256File } from "./reference-capture";
import { requirementsFile } from "./requirements-document";
import { assertStage90Manifest, loadCanonicalTrustedExpectations } from "./stage-score";
import { binary, expected, stage } from "./stage-score-fixture-expected";
export function registerLoaderCanonicalManifestWhose(): void {
  test("rejects reported improvements that differ from the measured candidate", () => {
    for (const change of [
      { observedMs: 99 },
      { observedMemoryBytes: 999 },
      { measurementPairs: 2 },
    ]) {
      const value = stage();
      value.performance.phases = value.performance.phases.map((phase, index) =>
        index === 0 ? { ...phase, ...change } : phase,
      );
      expect(() => assertStage90Manifest(value, expected)).toThrow("performance");
    }
  });
  test("accepts exact trusted coverage and all required performance phases", () => {
    expect(() => assertStage90Manifest(stage(), expected)).not.toThrow();
  });
  test("rejects threshold, actual-Y, reference, and negative performance mutations", () => {
    const value = stage();
    expect(() => assertStage90Manifest({ ...value, threshold: 99 }, expected)).toThrow("profile");
    expect(() =>
      assertStage90Manifest(
        { ...value, images: value.images.map((image) => ({ ...image, actualScrollY: 50 })) },
        expected,
      ),
    ).toThrow("contract");
    expect(() =>
      assertStage90Manifest(
        {
          ...value,
          images: value.images.map((image) => ({ ...image, referenceSha256: "d".repeat(64) })),
        },
        expected,
      ),
    ).toThrow("provenance");
    expect(() =>
      assertStage90Manifest(
        {
          ...value,
          performance: { ...value.performance, phases: value.performance.phases.slice(0, 4) },
        },
        expected,
      ),
    ).toThrow("phases");
  });
  test("loader binds a registered canonical fixture under the catalog fixture root", () => {
    const temporary = fs.mkdtempSync(path.join(os.tmpdir(), "stage90-registered-source-"));
    const reportPath = path.join(temporary, "scroll.json");
    const sourcePath = path.resolve("tests/fixtures/html/aspects/typography.html");
    const capturePath = path.join(temporary, "scroll.png");
    fs.writeFileSync(capturePath, "fixture capture");
    fs.writeFileSync(
      reportPath,
      JSON.stringify({
        htmlPath: sourcePath,
        htmlSha256: sha256File(sourcePath),
        viewport: { width: 1280, height: 900, scale: 1 },
        maxScrollY: 1,
        scrolls: [{ name: "0", actual: 0, capturePath }],
      }),
    );
    const performancePath = path.join(temporary, "performance.json");
    fs.writeFileSync(performancePath, JSON.stringify({ performance: expected.performance }));
    try {
      const trusted = loadCanonicalTrustedExpectations(
        "tests/fixtures/html/feature-catalog.json",
        [reportPath],
        [],
        binary,
        performancePath,
      );
      expect(trusted.images.map((image) => image.caseId)).toEqual(["typography"]);
    } finally {
      fs.rmSync(temporary, { recursive: true, force: true });
    }
  });
  test("loader rejects a canonical manifest whose fixture is absent from the catalog", () => {
    const temporary = fs.mkdtempSync(path.join(os.tmpdir(), "stage90-loader-"));
    const reportPath = path.join(temporary, "scroll.json");
    const sourcePath = requirementsFile();
    const report = {
      htmlPath: sourcePath,
      htmlSha256: sha256File(sourcePath),
      viewport: { width: 1280, height: 900, scale: 1 },
      maxScrollY: 1,
      scrolls: [
        {
          name: "0",
          actual: 0,
          capturePath: "tmp/html-scroll-coverage/full-png-current-1280/scroll/000.png",
        },
      ],
    };
    fs.writeFileSync(reportPath, JSON.stringify(report));
    const performancePath = path.join(temporary, "performance.json");
    fs.writeFileSync(performancePath, JSON.stringify({ performance: {} }));
    try {
      expect(() =>
        loadCanonicalTrustedExpectations(
          "tests/fixtures/html/feature-catalog.json",
          [reportPath],
          [],
          binary,
          performancePath,
        ),
      ).toThrow("absent from catalog");
    } finally {
      fs.rmSync(temporary, { recursive: true, force: true });
    }
  });
}
