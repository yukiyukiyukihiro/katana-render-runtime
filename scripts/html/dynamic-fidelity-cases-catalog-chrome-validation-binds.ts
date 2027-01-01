import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import {
  expectCatalogPlanArgumentsRejected,
  expectCatalogPlanCollisionPreservesBytes,
  expectPhysicalCatalogPlan,
  runCatalogPlanCli,
} from "./dynamic-fidelity-fixture-unknown-timer-diagnostic";
import { fidelityAcceptancePlan } from "./fidelity-acceptance-cli";
export function registerCatalogChromeValidationBinds(): void {
  test("catalog plan CLI writes the exact physical 84 tuples without overwriting", () => {
    const directory = fs.mkdtempSync(path.resolve("tmp/html84-plan-cli-"));
    const output = path.join(directory, "exact84-plan.json");
    try {
      expectCatalogPlanArgumentsRejected(output);
      expect(runCatalogPlanCli(output).exitCode).toBe(0);
      expectPhysicalCatalogPlan(output);
      expectCatalogPlanCollisionPreservesBytes(output);
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
  test("catalog plan rejects sparse output arguments", () => {
    const argv: string[] = [];
    argv.length = 2;
    argv[0] = "catalog-stage90-plan";
    expect(() => fidelityAcceptancePlan(argv)).toThrow();
  });
  test("catalog validation binds candidate and independent trusted plan", () => {
    expect(
      fidelityAcceptancePlan([
        "catalog-stage90-validate",
        "candidate-suite.json",
        "independent-trusted-plan.json",
      ]),
    ).toEqual({
      kind: "catalog-stage90-validate",
      candidateSuite: "candidate-suite.json",
      trustedPlan: "independent-trusted-plan.json",
    });
    expect(() => fidelityAcceptancePlan(["catalog-stage90-validate", "candidate.json"])).toThrow();
  });
  test("catalog Chrome validation binds exactly one manifest and plan", () => {
    expect(
      fidelityAcceptancePlan([
        "catalog-stage90-validate-captures",
        "captures.json",
        "condition-plan.json",
      ]),
    ).toEqual({
      kind: "catalog-stage90-validate-captures",
      captureManifest: "captures.json",
      conditionPlan: "condition-plan.json",
    });
    expect(() =>
      fidelityAcceptancePlan(["catalog-stage90-validate-captures", "captures.json"]),
    ).toThrow();
    expect(() =>
      fidelityAcceptancePlan([
        "catalog-stage90-validate-captures",
        "captures.json",
        "condition-plan.json",
        "extra",
      ]),
    ).toThrow();
  });
}
