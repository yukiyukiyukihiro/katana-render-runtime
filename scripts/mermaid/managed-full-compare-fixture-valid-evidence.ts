import { expect } from "bun:test";
import type { LanguageAcceptance } from "./managed-full-compare-language";
import { runManagedCommand } from "./managed-full-compare-process";
import { ReferenceScorePolicy } from "./reference_score_policy";
export function typedLanguageAcceptance(language: "en" | "ja"): LanguageAcceptance {
  const pin = { path: `/tmp/${language}-fixture`, sha256: "0".repeat(64), size: 0 };
  return {
    language,
    fixtureCount: language === "en" ? 59 : 58,
    minimumScore: 100,
    accepted: true,
    failedScores: [],
    failures: [],
    fixtureSources: [],
    buildReceipt: pin.path,
    nativeBindings: pin,
    rasterReceipt: pin,
    rasterProcessEvidence: pin,
    comparison: pin,
    bindingConfig: pin,
    nativeFrameBuildProof: pin,
  };
}
export function expectManagedToolRejections(
  outputRoot: string,
  cwd: string,
  tool: { kind: "bun" | "python3"; path: string; sha256: string },
): void {
  const args = [tool.path, "scripts/mermaid/produce_raster_process_evidence.py"];
  expect(() =>
    runManagedCommand(outputRoot, "wrong-hash", args, cwd, { ...tool, sha256: "0".repeat(64) }),
  ).toThrow();
  expect(() =>
    runManagedCommand(outputRoot, "wrong-role", args, cwd, { ...tool, kind: "bun" }),
  ).toThrow();
  expect(() =>
    runManagedCommand(outputRoot, "unknown-script", [tool.path, "scripts/unknown.py"], cwd, tool),
  ).toThrow();
  expect(() =>
    runManagedCommand(outputRoot, "wrong-executable", ["/bin/false", ...args.slice(1)], cwd, tool),
  ).toThrow();
}
export function validEvidence(expected: string[]) {
  const policy = new ReferenceScorePolicy(99);
  return {
    scores: expected.map((slug) => {
      const threshold = policy.thresholdFor(slug);
      return {
        slug,
        score: Math.max(99, threshold.minScore),
        rgbScore: Math.max(99, threshold.minScore),
        scoreSemantics: "rgb-v1" as const,
        canvasRmseScore: Math.max(99, threshold.minScore),
        canvasMaeScore: Math.max(99, threshold.minScore),
        contentRmseScore: Math.max(99, threshold.minScore),
        contentMaeScore: Math.max(99, threshold.minScore),
        minScore: threshold.minScore,
        exceptionReason: threshold.reason,
        passed: true,
      };
    }),
    inventory: {
      contract: "explicit-fixture-directory-and-glob",
      expected,
      scored: expected,
      skippedEmpty: [],
    },
    context: {
      mode: "strictVendorOriginal",
      scope: "formal",
      expectedSlugCount: expected.length,
      emptySlugCount: 0,
      scoreThreshold: 99,
      formalAccepted: false,
      independentGold: false,
      scoreSemantics: "rgb-v1",
    },
  };
}
