import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { executableProbeRequest } from "./managed-full-compare-fixture-executable-probe-request";
import { validRequest } from "./managed-full-compare-fixture-valid-request";
import {
  assertManagedOutputRoot,
  captureCanonicalFixtureSources,
  parseManagedFullCompareRequest,
  validatePinnedInputs,
} from "./managed-full-compare-input";
import {
  type FullScoreAcceptance,
  requireFullScoreAcceptance,
} from "./managed-full-compare-results";
export function registerInputPinsCanonical(): void {
  test("managed native frame verification and capture follow raster PNG production", () => {
    const read = (name: string) =>
      fs.readFileSync(path.join(import.meta.dir, `${name}.ts`), "utf8");
    const entry = read("managed-full-compare-language");
    const run = read("managed-full-compare-language-run");
    const source = read("managed-language-render");
    const capture = read("managed-full-compare-language-capture-native-frame");
    expect(entry).toContain(
      'export { runManagedLanguage } from "./managed-full-compare-language-run"',
    );
    expect(run).toContain('import { renderLanguage } from "./managed-language-render"');
    expect(run).toContain("const context = renderLanguage(");
    expect(source).toContain('from "./managed-full-compare-language-capture-native-frame"');
    const rasterProcess = source.indexOf("-raster-process`"),
      rasterOutputValidation = source.indexOf(
        "if (!fs.existsSync(rasterEvidence) || !fs.existsSync(rasterReceipt))",
      ),
      sidecarValidation = source.indexOf(
        "assertNativeFrameInputs(nativeEvidenceValue, svgDirectory, rasterPairs, slugs)",
      ),
      frameCapture = source.indexOf("const captured = captureNativeFrame(");

    expect(rasterProcess).toBeGreaterThanOrEqual(0);
    expect(rasterOutputValidation).toBeGreaterThan(rasterProcess);
    expect(sidecarValidation).toBeGreaterThan(rasterOutputValidation);
    expect(frameCapture).toBeGreaterThan(rasterOutputValidation);
    expect(capture).toContain("readNativeFrameCaptureConfig(capture.config)");
    expect(capture).toContain("scale: config.scale");
    expect(capture).toContain("scrollY: config.scrollY");
  });
  test("managed full acceptance rejects partial inventory or any score below 99", () => {
    const en: FullScoreAcceptance = {
      language: "en",
      fixtureCount: 59,
      minimumScore: 99,
      accepted: true,
    };
    const ja: FullScoreAcceptance = {
      language: "ja",
      fixtureCount: 58,
      minimumScore: 99,
      accepted: true,
    };
    expect(() => requireFullScoreAcceptance([en, ja])).not.toThrow();
    expect(() => requireFullScoreAcceptance([{ ...en, fixtureCount: 55 }, ja])).toThrow();
    expect(() => requireFullScoreAcceptance([en, { ...ja, minimumScore: 98.999 }])).toThrow();
    expect(() => requireFullScoreAcceptance([en, { ...ja, accepted: false }])).toThrow();
    expect(() => requireFullScoreAcceptance([ja, en])).toThrow();
  });
  test("managed full request accepts only official templates and official pins", () => {
    const request = validRequest();
    expect(() => parseManagedFullCompareRequest(request)).not.toThrow();
    const languageWithOldCandidateBinding = {
      ...request,
      languages: {
        ...request.languages,
        en: {
          ...request.languages.en,
          candidateBinding: { path: "/repo/old-candidate.json", sha256: "b".repeat(64) },
        },
      },
    };
    expect(() => parseManagedFullCompareRequest(languageWithOldCandidateBinding)).toThrow();
  });
  test("managed full input pins canonical fixture bytes and ignored output roots", () => {
    const repositoryRoot = path.resolve(process.cwd());
    for (const [language, count] of [
      ["en", 59],
      ["ja", 58],
    ] as const) {
      const inventory = captureCanonicalFixtureSources(repositoryRoot, language);
      expect(inventory.slugs).toHaveLength(count);
      expect(inventory.sources).toHaveLength(count + 1);
      expect(inventory.sources.filter((source) => source.empty)).toHaveLength(1);
      expect(
        inventory.sources.every(
          (source) =>
            /^[a-f0-9]{64}$/.test(source.markdownSha256) &&
            /^[a-f0-9]{64}$/.test(source.originalFenceSourceSha256) &&
            /^[a-f0-9]{64}$/.test(source.canonicalSourceSha256),
        ),
      ).toBe(true);
    }

    const tempParent = fs.mkdtempSync(
      path.join(repositoryRoot, "tmp", "managed-output-validation-"),
    );
    try {
      expect(() =>
        assertManagedOutputRoot(path.join(tempParent, "run"), repositoryRoot),
      ).not.toThrow();
      expect(() =>
        assertManagedOutputRoot(path.join(repositoryRoot, "outside-tmp"), repositoryRoot),
      ).toThrow();
      expect(() =>
        assertManagedOutputRoot(path.join(repositoryRoot, "tmp"), repositoryRoot),
      ).toThrow();
    } finally {
      fs.rmSync(tempParent, { recursive: true, force: true });
    }
  });
  test("managed probe preflight follows Node X_OK semantics before expensive work", () => {
    const root = path.resolve(process.cwd());
    const parent = fs.mkdtempSync(path.join(root, "tmp", "managed-probe-executable-"));
    try {
      const request = executableProbeRequest(root, parent);
      if (process.platform === "win32") {
        expect(() => validatePinnedInputs(request)).not.toThrow();
      } else {
        expect(() => validatePinnedInputs(request)).toThrow(
          "native frame probe binary is not executable",
        );
      }
      for (const language of ["en", "ja"] as const) {
        const probe = request.languages[language].nativeFrameCapture?.probeBinary;
        if (probe === undefined) throw new Error(`${language} probe fixture is missing`);
        fs.chmodSync(probe.path, 0o755);
      }
      expect(() => validatePinnedInputs(request)).not.toThrow();
    } finally {
      fs.rmSync(parent, { recursive: true, force: true });
    }
  });
}
