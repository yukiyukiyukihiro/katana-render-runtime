import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { runCatalogPlanCli } from "./dynamic-fidelity-fixture-unknown-timer-diagnostic";
import { fidelityAcceptancePlan, runFidelityAcceptance } from "./fidelity-acceptance-cli";
import { sha256File } from "./reference-capture";
export function registerCatalogChromeValidationUnverified(): void {
  test("catalog Chrome validation rejects unverified captures before accepting transported files", async () => {
    const directory = fs.mkdtempSync(path.resolve("tmp/html84-chrome-validation-cli-"));
    const planPath = path.join(directory, "plan.json");
    const manifestPath = path.join(directory, "captures.json");
    const fontRequestPath = path.join(directory, "font-request.json");
    const fontResponsePath = path.join(directory, "font-response.json");
    try {
      expect(runCatalogPlanCli(planPath).exitCode).toBe(0);
      fs.writeFileSync(fontRequestPath, "{}");
      const fontRequestSha256 = sha256File(fontRequestPath);
      fs.writeFileSync(
        fontResponsePath,
        JSON.stringify({
          schema: "krr-chrome-font-identity-response-v1",
          requestSha256: fontRequestSha256,
          inventoryMethod: "fixture-method",
          inventoryLimit: "fixture-limit",
          captures: [],
        }),
      );
      const fontResponseSha256 = sha256File(fontResponsePath);
      const fontResponseSizeBytes = fs.statSync(fontResponsePath).size;
      const plan = JSON.parse(fs.readFileSync(planPath, "utf8")) as {
        catalogPath: string;
        catalogSha256: string;
        conditions: Array<Record<string, unknown>>;
      };
      const binaryPath = fs.realpathSync(process.execPath);
      const binarySha256 = sha256File(binaryPath);
      const buildReport = path.join(directory, "capture-build.jsonl");
      fs.writeFileSync(
        buildReport,
        JSON.stringify({
          reason: "compiler-artifact",
          executable: binaryPath,
          target: { name: "katana_render_runtime", kind: ["lib"] },
          profile: { test: true },
        }),
      );
      const proofPath = path.join(directory, "capture-binary-proof.json");
      fs.writeFileSync(
        proofPath,
        JSON.stringify({
          schema: "krr-html84-capture-binary-v1",
          buildReport,
          buildReportSha256: sha256File(buildReport),
          source: binaryPath,
          path: binaryPath,
          sha256: binarySha256,
        }),
      );
      fs.writeFileSync(
        manifestPath,
        JSON.stringify({
          schema: "krr-html84-catalog-captures-v2",
          profile: "catalog-stage90-captures",
          threshold: 90,
          acceptance: false,
          catalogPath: plan.catalogPath,
          catalogSha256: plan.catalogSha256,
          planPath,
          planSha256: sha256File(planPath),
          binaryPath: fs.realpathSync(process.execPath),
          binarySha256: sha256File(process.execPath),
          binaryProof: { path: proofPath, sha256: sha256File(proofPath) },
          currentBuild: {
            path: buildReport,
            sha256: sha256File(buildReport),
            source: binaryPath,
            binarySha256,
          },
          fontIdentityProbe: {
            request: { path: fontRequestPath, sha256: fontRequestSha256, sizeBytes: 2 },
            response: {
              path: fontResponsePath,
              sha256: fontResponseSha256,
              sizeBytes: fontResponseSizeBytes,
            },
            binary: {
              path: fs.realpathSync(process.execPath),
              sha256: sha256File(process.execPath),
            },
          },
          conditions: plan.conditions.map((condition) => ({
            ...condition,
            status: "unverified",
          })),
        }),
      );
      await expect(
        runFidelityAcceptance(["catalog-stage90-validate-captures", manifestPath, planPath]),
      ).rejects.toThrow("catalog raw capture is not verified");
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
  test.each([
    [
      "reports-final",
      "final",
      "tmp/html-fidelity/visual-feature-results.json",
      "tmp/html-fidelity/dynamic/script-feature-results.json",
    ],
    [
      "reports-interim",
      "interim",
      "tmp/html-fidelity/interim/interim-visual-feature-results.json",
      "tmp/html-fidelity/dynamic-interim/interim-script-feature-results.json",
    ],
    [
      "reports-release95",
      "release95",
      "tmp/html-fidelity/release95/release95-visual-feature-results.json",
      "tmp/html-fidelity/dynamic-release95/release95-script-feature-results.json",
    ],
  ] as const)("%s binds both report paths", (mode, phase, visualReport, scriptReport) => {
    expect(fidelityAcceptancePlan([mode])).toEqual({
      kind: "reports",
      phase,
      visualReport,
      scriptReport,
    });
  });
}
