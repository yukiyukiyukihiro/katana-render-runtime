import { afterAll, beforeAll, describe, expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { validateCatalogChromeCaptures } from "./fidelity-acceptance-cli";
import { ImageComparisonSession } from "./image-comparison-session";
import {
  assertCatalogStage90ConditionPlan,
  createCatalogStage90ConditionPlan,
  requiredStageScoreTuples,
  validateCatalogRawStage90Captures,
} from "./stage-score-suite";
import { addFontIdentityEvidence } from "./stage-score-suite-fixture-add-font-identity-evidence";
import {
  introducePhysicalFontMismatch,
  requireJsonObject,
} from "./stage-score-suite-fixture-introduce-physical-font-mismatch";
import { type JsonObject, viewportPng } from "./stage-score-suite-fixture-navigation-link-fixtures";
import { rawCaptureFixture } from "./stage-score-suite-fixture-raw-capture";
export function registerPhysicalCatalogCaptureV2(): void {
  test("image comparison session rehashes rewritten files and isolates thresholds", () => {
    const temporary = fs.mkdtempSync(path.resolve("tmp/image-comparison-session-"));
    try {
      const reference = viewportPng(temporary, { width: 4, height: 4, scale: 1 });
      const candidate = path.join(temporary, "candidate.png");
      fs.copyFileSync(reference, candidate);
      const session = new ImageComparisonSession();
      const first = session.compare(reference, candidate, 90);
      first.dimensions.width = 0;
      expect(session.compare(reference, candidate, 90).dimensions.width).toBeGreaterThan(0);
      const threshold = session.compare(reference, candidate, 99);
      expect(threshold.minScore).toBe(99);
      const rewritten = Bun.spawnSync(["magick", "-size", "4x4", "xc:black", candidate]);
      if (rewritten.exitCode !== 0) throw new Error("failed to rewrite candidate PNG");
      expect(session.compare(reference, candidate, 90).passed).toBe(false);
    } finally {
      fs.rmSync(temporary, { recursive: true, force: true });
    }
  });
  test("exports the same exact catalog-authoritative 84 condition tuples", () => {
    const tuples = requiredStageScoreTuples();
    expect(tuples).toHaveLength(84);
    expect(new Set(tuples.map((tuple) => tuple.conditionId)).size).toBe(84);
    expect(tuples).toContainEqual({
      conditionId: "typography/ja-en-mixed/1280x900@1",
      caseId: "typography",
      state: "ja-en-mixed",
      operationKind: "load-and-observe-target",
      targetSelector: ".mixed",
      viewport: { width: 1280, height: 900, scale: 1 },
    });
    expect(tuples).toContainEqual({
      conditionId: "resources/expected-state/620x900@1",
      caseId: "resources",
      state: "expected-state",
      operationKind: "script-await-resource-font",
      viewport: { width: 620, height: 900, scale: 1 },
    });
  });
  test("pins the physical exact-84 plan to current fixture and catalog bytes", () => {
    const plan = createCatalogStage90ConditionPlan();
    expect(plan.conditions).toHaveLength(84);
    expect(() => assertCatalogStage90ConditionPlan(plan as unknown as JsonValue)).not.toThrow();
    expect(() =>
      assertCatalogStage90ConditionPlan({
        ...plan,
        conditions: plan.conditions.slice(1),
      } as unknown as JsonValue),
    ).toThrow(/coverage is incomplete/);
    expect(() =>
      assertCatalogStage90ConditionPlan({
        ...plan,
        conditions: plan.conditions.map((condition, index) =>
          index === 0 ? { ...condition, sourceSha256: "0".repeat(64) } : condition,
        ),
      } as unknown as JsonValue),
    ).toThrow(/source differs/);
  });
  describe("physical catalog capture v2 receipts", () => {
    let fixture: ReturnType<typeof rawCaptureFixture>;
    beforeAll(() => {
      fixture = rawCaptureFixture();
    });
    afterAll(() => fixture?.cleanup());

    test("validates 84 real receipt pairs and scores every independent raw image", () => {
      const results = validateCatalogRawStage90Captures(
        fixture.manifest,
        fixture.plan,
        fixture.planPath,
      );
      expect(results).toHaveLength(84);
      expect(results.every((result) => result.score === 100)).toBe(true);
    });

    test.each([
      "missing schema",
      "wrong schema",
      "missing proof",
      "changed proof",
      "missing current build",
    ] as const)("rejects catalog capture v2 with %s", (change) => {
      const manifest = { ...fixture.manifest };
      if (change === "missing schema") delete manifest.schema;
      if (change === "wrong schema") manifest.schema = "krr-html84-catalog-captures-v1";
      if (change === "missing proof") delete manifest.binaryProof;
      if (change === "missing current build") delete manifest.currentBuild;
      if (change === "changed proof") {
        const proof = manifest.binaryProof as JsonObject;
        manifest.binaryProof = { ...proof, sha256: "0".repeat(64) };
      }
      expect(() =>
        validateCatalogRawStage90Captures(manifest, fixture.plan, fixture.planPath),
      ).toThrow();
    });
  });
  test.each([
    ["matching physical font", false],
    ["physical font mismatch", true],
  ] as const)("CLI validates %s evidence", (_label, mismatch) => {
    const fixture = rawCaptureFixture();
    try {
      const paths = addFontIdentityEvidence(fixture);
      if (mismatch) introducePhysicalFontMismatch(fixture, paths);
      const result = requireJsonObject(
        validateCatalogChromeCaptures(paths.manifestPath, fixture.planPath),
        "CLI result",
      );
      expect(result.acceptance).toBe(!mismatch);
      expect(result.fontIdentityEquivalence).toBe(mismatch ? "not-established" : "established");
      if (mismatch) expect(result.fontIdentityDiagnostics).not.toEqual([]);
      else expect(result.fontIdentityDiagnostics).toEqual([]);
    } finally {
      fixture.cleanup();
    }
  });
}
