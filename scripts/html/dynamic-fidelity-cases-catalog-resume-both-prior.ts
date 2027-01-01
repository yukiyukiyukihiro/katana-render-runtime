import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { fidelityAcceptancePlan } from "./fidelity-acceptance-cli";
import { sha256File } from "./reference-capture";
import { createCatalogStage90ConditionPlan } from "./stage-score-suite";
import { filterObserverReusableConditions } from "./visual-state-fidelity";
export function registerCatalogResumeBothPrior(): void {
  test("system font diagnostics accept only an absolute observer executable and SHA pin", () => {
    const mode = "catalog-stage90-system-fonts";
    const executable = "/opt/observers/headless_shell";
    const sha256 = "a".repeat(64);
    expect(fidelityAcceptancePlan([mode, executable, sha256])).toEqual({
      kind: mode,
      observer: { path: executable, sha256 },
    });
    for (const argv of [
      [mode, "headless_shell", sha256],
      [mode, executable, "bad"],
      [mode, executable, sha256, "extra"],
    ]) {
      expect(() => fidelityAcceptancePlan(argv)).toThrow(/invalid observer arguments/);
    }
  });
  test("catalog resume requires both prior manifests and preserves the complete capture contract", () => {
    const argv = ["catalog-stage90-capture", "build.jsonl", "plan.json", "out"];
    const original = fidelityAcceptancePlan(argv);
    if (original.kind !== "catalog-stage90-capture")
      throw new Error("expected the catalog capture plan");
    const observationManifestPath = "prior-observation.json";
    const finalizedManifestPath = "prior-finalized.json";
    expect(
      fidelityAcceptancePlan([...argv, observationManifestPath, finalizedManifestPath]),
    ).toEqual({
      ...original,
      resume: { observationManifestPath, finalizedManifestPath },
    });
    for (const incomplete of [
      [observationManifestPath],
      [observationManifestPath, ""],
      ["", finalizedManifestPath],
      [observationManifestPath, finalizedManifestPath, "extra"],
    ])
      expect(() => fidelityAcceptancePlan([...argv, ...incomplete])).toThrow();

    const chromePath = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
    const chromeSha256 = "a".repeat(64);
    const pinnedChrome = [
      "--chrome-executable",
      chromePath,
      "--chrome-executable-sha256",
      chromeSha256,
    ];
    expect(fidelityAcceptancePlan([...argv, ...pinnedChrome, "--font-observer"])).toMatchObject({
      chromeExecutable: {
        executablePath: chromePath,
        executableSha256: chromeSha256,
        fontObserver: true,
      },
    });
    for (const invalid of [
      [...argv, "--font-observer"],
      [...argv, "--font-observer", ...pinnedChrome],
      [...argv, ...pinnedChrome, "--font-observer", "--font-observer"],
    ])
      expect(() => fidelityAcceptancePlan(invalid)).toThrow();
    expect(
      fidelityAcceptancePlan([
        ...argv,
        "--chrome-executable",
        chromePath,
        "--chrome-executable-sha256",
        chromeSha256,
      ]),
    ).toMatchObject({
      chromeExecutable: { executablePath: chromePath, executableSha256: chromeSha256 },
    });
    expect(() => fidelityAcceptancePlan([...argv, "--chrome-executable", chromePath])).toThrow();
    expect(() =>
      fidelityAcceptancePlan([
        ...argv,
        observationManifestPath,
        finalizedManifestPath,
        "--chrome-executable",
        chromePath,
        "--chrome-executable-sha256",
        "not-a-sha256",
      ]),
    ).toThrow();
  });
  test("observer resume rejects an old receipt without a trace binding", () => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), "catalog-observer-resume-"));
    try {
      const plan = createCatalogStage90ConditionPlan();
      const tuple = plan.conditions[0];
      if (!tuple) throw new Error("catalog plan has no conditions");
      const receiptPath = path.join(directory, "chrome-receipt.json");
      const receipt = {
        schema: "krr-html84-chrome-condition-v1",
        status: "observed",
        conditionId: tuple.conditionId,
        caseId: tuple.caseId,
        boundaryState: tuple.state,
        operationKind: tuple.operationKind,
        sourceSha256: tuple.sourceSha256,
        binarySha256: sha256File(process.execPath),
        viewport: tuple.viewport,
      };
      fs.writeFileSync(receiptPath, JSON.stringify(receipt));
      const row = {
        ...tuple,
        binarySha256: receipt.binarySha256,
        chromeReceiptPath: receiptPath,
        chromeReceiptSha256: sha256File(receiptPath),
      } as unknown as JsonValue;
      const result = filterObserverReusableConditions(
        plan,
        [tuple.conditionId],
        new Map([[tuple.conditionId, row]]),
        new Map([[tuple.conditionId, row]]),
        {
          chromeExecutablePath: process.execPath,
          chromeExecutableSha256: receipt.binarySha256,
        },
      );
      expect(result.reusableConditionIds).toEqual([]);
      expect(result.rejected).toEqual([
        {
          conditionId: tuple.conditionId,
          reason: "finalized Chrome receipt has no observer trace binding",
        },
      ]);
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
}
