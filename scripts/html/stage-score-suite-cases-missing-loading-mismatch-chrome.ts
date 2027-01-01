import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { validateCatalogChromeCaptures } from "./fidelity-acceptance-cli";
import { sha256File } from "./reference-capture";
import {
  assertCatalogCaptureIdentity,
  inspectCatalogRawStage90Reuse,
  validateCatalogRawStage90Captures,
} from "./stage-score-suite";
import {
  addFontIdentityEvidence,
  identityFixture,
  identityMutations,
} from "./stage-score-suite-fixture-add-font-identity-evidence";
import {
  readJsonObject,
  requireJsonObject,
  reuseContext,
  writePinnedJson,
  writePinnedManifest,
} from "./stage-score-suite-fixture-introduce-physical-font-mismatch";
import { rawCaptureFixture } from "./stage-score-suite-fixture-raw-capture";
import {
  objectConditions,
  requiredString,
} from "./stage-score-suite-fixture-raw-capture-condition";
export function registerMissingLoadingMismatchChrome(): void {
  test.each(["missing", "loading", "mismatch"] as const)(
    "rejects Chrome font readiness evidence: %s",
    (mode) => {
      const fixture = rawCaptureFixture();
      try {
        const paths = addFontIdentityEvidence(fixture);
        const first = objectConditions(fixture.manifest)[0];
        if (!first) throw new Error("missing readiness fixture condition");
        if (mode === "missing") delete first.fontReadiness;
        if (mode === "loading") {
          const receipt = readJsonObject(
            requiredString(first.chromeReceiptPath, "Chrome receipt path"),
          );
          receipt.fontReadiness = { status: "loading" };
          const receiptPath = requiredString(first.chromeReceiptPath, "Chrome receipt path");
          writePinnedJson(receipt, receiptPath);
          first.chromeReceiptSha256 = sha256File(receiptPath);
          first.fontReadiness = { status: "loading" };
        }
        if (mode === "mismatch") first.fontReadiness = { status: "loading" };
        writePinnedManifest(fixture, paths.manifestPath);
        if (mode === "loading") {
          expect(() => validateCatalogChromeCaptures(paths.manifestPath, fixture.planPath)).toThrow(
            /Chrome fonts are not ready/,
          );
          return;
        }
        const result = requireJsonObject(
          validateCatalogChromeCaptures(paths.manifestPath, fixture.planPath),
          "CLI result",
        );
        expect(result.acceptance).toBe(false);
        expect(result.fontIdentityEquivalence).toBe("not-established");
      } finally {
        fixture.cleanup();
      }
    },
  );
  test("raw stage90 adapter rejects a capture that is not strictly observed", () => {
    const fixture = rawCaptureFixture();
    try {
      const first = objectConditions(fixture.manifest)[0];
      if (!first) throw new Error("missing raw fixture row");
      first.status = "unverified";
      expect(() =>
        validateCatalogRawStage90Captures(fixture.manifest, fixture.plan, fixture.planPath),
      ).toThrow(/not verified/);
    } finally {
      fixture.cleanup();
    }
  });
  test("raw stage90 reuse inspection accepts only current binary and Chrome receipts", () => {
    const fixture = rawCaptureFixture();
    try {
      const context = reuseContext(fixture);
      const result = inspectCatalogRawStage90Reuse(fixture.manifest, fixture.plan, context);
      expect(result.reusableConditionIds).toHaveLength(84);
      expect(result.rejected).toHaveLength(0);
    } finally {
      fixture.cleanup();
    }
  });
  test.each(identityMutations)("raw stage90 identity rejects %s", (_label, mutate) => {
    const { fixture, condition, capture } = identityFixture();
    try {
      const binarySha = requiredString(fixture.manifest.binarySha256, "fixture binary SHA");
      expect(() => assertCatalogCaptureIdentity(condition, capture, binarySha)).not.toThrow();
      mutate(capture);
      expect(() => assertCatalogCaptureIdentity(condition, capture, binarySha)).toThrow(
        /catalog raw capture identity differs/,
      );
    } finally {
      fixture.cleanup();
    }
  });
  test("raw stage90 identity validation leaves late metadata checks to the strict reader", () => {
    const { fixture, condition, capture } = identityFixture();
    try {
      const binarySha256 = requiredString(capture.binarySha256, "binary SHA");
      capture.status = "unverified";
      expect(() => assertCatalogCaptureIdentity(condition, capture, binarySha256)).not.toThrow();
      expect(() =>
        validateCatalogRawStage90Captures(fixture.manifest, fixture.plan, fixture.planPath),
      ).toThrow(/not verified/);
    } finally {
      fixture.cleanup();
    }
  });
  test("raw stage90 reuse inspection rejects an invalid current plan before cache review", () => {
    const fixture = rawCaptureFixture();
    try {
      const invalidPlan = { ...fixture.plan, conditions: [] };
      expect(() =>
        inspectCatalogRawStage90Reuse(fixture.manifest, invalidPlan, reuseContext(fixture)),
      ).toThrow(/condition coverage is incomplete/);
    } finally {
      fixture.cleanup();
    }
  });
  test("raw stage90 reuse inspection accepts a copied current plan", () => {
    const fixture = rawCaptureFixture();
    try {
      const copiedPlanPath = path.join(path.dirname(fixture.planPath), "copied-plan.json");
      fs.writeFileSync(copiedPlanPath, fs.readFileSync(fixture.planPath));
      const result = inspectCatalogRawStage90Reuse(fixture.manifest, fixture.plan, {
        ...reuseContext(fixture),
        planPath: copiedPlanPath,
      });
      expect(result.reusableConditionIds).toHaveLength(84);
      expect(result.rejected).toHaveLength(0);
    } finally {
      fixture.cleanup();
    }
  });
}
