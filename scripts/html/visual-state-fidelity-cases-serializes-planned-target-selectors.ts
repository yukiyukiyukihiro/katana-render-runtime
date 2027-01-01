import { expect, test } from "bun:test";
import { loadFeatureCatalog } from "./feature-catalog";
import { createCatalogStage90ConditionPlan } from "./stage-score-suite";
import { catalogConditionIdentityFields, VISUAL_STATE_SPECS } from "./visual-state-fidelity";
export function registerSerializesPlannedTargetSelectors(): void {
  test("defines each of the 23 visual catalog states exactly once", () => {
    const catalog = loadFeatureCatalog();
    const required = catalog.visualAspects.flatMap((entry) =>
      (entry.boundaryStates ?? []).map((state) => `${entry.id}/${state}`),
    );
    const actual = VISUAL_STATE_SPECS.map((spec) => `${spec.caseId}/${spec.state}`);
    expect(actual).toHaveLength(23);
    expect(new Set(actual).size).toBe(23);
    expect([...actual].sort()).toEqual([...required].sort());
    expect(VISUAL_STATE_SPECS.every((spec) => spec.targetSelector && spec.expression)).toBe(true);
    expect(
      VISUAL_STATE_SPECS.some(
        (spec) => spec.caseId === "navigation" && spec.state === "all-toc-links",
      ),
    ).toBe(true);
  });
  test("serializes planned target selectors for both targeted and untargeted rows", () => {
    const plan = createCatalogStage90ConditionPlan();
    const targeted = plan.conditions.find((condition) => condition.targetSelector);
    const untargeted = plan.conditions.find((condition) => !condition.targetSelector);
    if (!targeted || !untargeted) throw new Error("plan lacks target selector boundary cases");
    const binarySha256 = "b".repeat(64);
    const targetedRoundTrip = JSON.parse(
      JSON.stringify(catalogConditionIdentityFields(targeted, targeted.sourceSha256, binarySha256)),
    ) as Record<string, unknown>;
    const untargetedRoundTrip = JSON.parse(
      JSON.stringify(
        catalogConditionIdentityFields(untargeted, untargeted.sourceSha256, binarySha256),
      ),
    ) as Record<string, unknown>;
    expect(targetedRoundTrip.targetSelector).toBe(targeted.targetSelector);
    expect(untargetedRoundTrip).not.toHaveProperty("targetSelector");
    expect(targetedRoundTrip.operationKind).toBe(targeted.operationKind);
    expect(untargetedRoundTrip.operationKind).toBe(untargeted.operationKind);
  });
}
