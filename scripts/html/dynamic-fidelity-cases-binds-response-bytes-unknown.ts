import { expect, test } from "bun:test";
import { createHash } from "node:crypto";
import { EventEmitter } from "node:events";
import fs from "node:fs";
import path from "node:path";
import type { Page } from "playwright";
import { captureDynamicStatePair, readKrrDynamicCapture } from "./dynamic-fidelity";
import { emitChromeResource } from "./dynamic-fidelity-fixture-emit-chrome-resource";
import { strictCatalogCaptureReport } from "./dynamic-fidelity-fixture-strict-catalog-capture-report";
import { withDynamicFixture } from "./dynamic-fidelity-fixture-unknown-timer-diagnostic";
import type { JsonValue } from "./dynamic-state";
import { readExpectedState } from "./feature-catalog";
import { sha256File } from "./reference-capture";
import {
  ChromeResourceBodyCollector,
  type ChromeResourceProvenance,
} from "./visual-state-fidelity";
export function registerBindsResponseBytesUnknown(): void {
  test("binds response bytes to an unknown source-pinned condition without hiding failures", async () => {
    await withDynamicFixture(async (_original, directory) => {
      const sourceSha256 = sha256File(_original);
      const successfulUrl = "file:///fixture/resource.js";
      const actualBytes = Buffer.from("observed response body bytes");
      const collectScenario = async (
        conditionId: string,
        request: Parameters<typeof emitChromeResource>[1],
      ): Promise<ChromeResourceProvenance> => {
        const page = new EventEmitter();
        const collector = new ChromeResourceBodyCollector(
          page as unknown as Page,
          conditionId,
          sourceSha256,
          path.join(directory, `${conditionId.replaceAll("/", "-")}.png`),
        );
        emitChromeResource(page, request);
        return collector.finish([request.url]);
      };
      const conditionId = "resources/success/1280x900@1";
      const resources = await collectScenario(conditionId, {
        url: successfulUrl,
        body: actualBytes,
      });
      expect(resources.inventoryComplete).toBe(true);
      expect(resources.requests).toHaveLength(1);
      const [resource] = resources.requests;
      expect(resource?.url).toBe(successfulUrl);
      expect(resource && fs.readFileSync(resource.bodyPath)).toEqual(actualBytes);
      expect(resource && sha256File(resource.bodyPath)).toBe(resource?.bytesSha256);
      expect(resource?.bodyPath).toContain(
        `${conditionId.replace(/[^a-zA-Z0-9.-]+/g, "_")}-resources-${sourceSha256}`,
      );

      const collisionCondition = "resources/output-collision/1280x900@1";
      const collisionDirectory = path.join(
        directory,
        `${collisionCondition.replace(/[^a-zA-Z0-9.-]+/g, "_")}-resources-${sourceSha256}`,
      );
      fs.mkdirSync(collisionDirectory);
      const bodySha256 = createHash("sha256").update(actualBytes).digest("hex");
      const collisionPath = path.join(collisionDirectory, `0000-${bodySha256}.body`);
      fs.writeFileSync(collisionPath, "preserve existing bytes");
      await expect(
        collectScenario(collisionCondition, { url: successfulUrl, body: actualBytes }),
      ).rejects.toThrow();
      expect(fs.readFileSync(collisionPath, "utf8")).toBe("preserve existing bytes");

      const incompleteScenarios: Array<{
        url: string;
        status?: number;
        bodyFailure?: boolean;
        failed?: boolean;
        pending?: boolean;
      }> = [
        { url: "file:///fixture/missing.svg", status: 404 },
        { url: "file:///fixture/body-unavailable.css", bodyFailure: true },
        { url: "file:///fixture/pending.png", pending: true },
        { url: "file:///fixture/failed.js", failed: true },
      ];
      let incompleteResources: ChromeResourceProvenance | undefined;
      for (const [index, scenario] of incompleteScenarios.entries()) {
        const observed = await collectScenario(`resources/failure-${index}/1280x900@1`, scenario);
        expect(observed.inventoryComplete).toBe(false);
        expect(observed.requests).toHaveLength(0);
        if (scenario.bodyFailure) incompleteResources = observed;
      }

      const { report, expected } = strictCatalogCaptureReport({
        directory,
        fixture: _original,
        caseId: "resources",
        boundaryState: "expected-state",
        operationKind: "script-load-observe",
        targetSelector: "#state",
        state: { loaded: true },
        operationEvidence: { kind: "script-load-observe", executed: true },
      });
      if (!incompleteResources) throw new Error("body failure scenario was not observed");
      report.resourceProvenance = incompleteResources as unknown as JsonValue;
      report.fontProvenance = [];
      const unknownReason = "Chrome selected font identity remains unknown";
      const unknown = {
        ...report,
        status: "unknown",
        unknownReason,
        operationEvidence: {
          schema: "krr-html84-operation-evidence-v1",
          kind: "script-load-observe",
          status: "unknown",
          reason: unknownReason,
        },
      };
      const reportPath = path.join(directory, "resource-condition-unknown.json");
      fs.writeFileSync(reportPath, JSON.stringify(unknown));
      const parsed = readKrrDynamicCapture(reportPath, expected);
      expect(parsed.status).toBe("unknown");
      if (parsed.status === "unknown") {
        expect(parsed.htmlSha256).toBe(sourceSha256);
        expect(parsed.conditionId).toBe(expected.conditionId);
        expect(JSON.stringify(parsed.resourceProvenance)).toBe(JSON.stringify(incompleteResources));
        expect(parsed.fontProvenance).toEqual([]);
      }
    });
  });
  test("pins the same HTML identity for both captures and result evidence", async () => {
    await withDynamicFixture(async (fixture) => {
      const expectedSha = sha256File(fixture);
      const expected = readExpectedState(fixture);
      const captureOrder: string[] = [];
      const pair = await captureDynamicStatePair(
        fixture,
        async () => {
          captureOrder.push("chrome");
          return expected;
        },
        (sourceSha) => {
          captureOrder.push("krr");
          expect(sourceSha).toBe(expectedSha);
          return expected;
        },
      );
      expect(captureOrder).toEqual(["chrome", "krr"]);
      expect(pair).toEqual({
        sourceSha256: expectedSha,
        chromeState: expected,
        krrState: expected,
      });
    });
  });
}
