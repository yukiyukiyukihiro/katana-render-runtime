import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { readKrrDynamicCapture } from "./dynamic-fidelity";
import {
  invalidOperationStatusEvidence,
  unknownCaptureWithObservedEvidence,
} from "./dynamic-fidelity-fixture-emit-chrome-resource";
import { strictCatalogCaptureReport } from "./dynamic-fidelity-fixture-strict-catalog-capture-report";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
export function registerValidatesTocClickFrame(): void {
  test("validates each all-TOC click, frame, hash and distinct capture file", () => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), "dynamic-all-toc-"));
    const fixture = path.resolve("tests/fixtures/html/aspects/navigation.html");
    const reportPath = path.join(directory, "catalog-report.json");
    const samePngBytes = "valid identical destination pixels";
    const pointerTrace = (targetNodeId: number, base: number, finalScroll: number): JsonValue[] =>
      ["move", "down", "up"].map((kind, index) => ({
        kind,
        targetNodeId,
        x: base,
        y: base,
        preFrame: { generation: 1 + index, scrollY: index },
        postFrame: {
          generation: 2 + index,
          scrollY: index === 2 ? finalScroll : index + 1,
        },
      }));
    const destinations = ["#a", "#b", "#c"];
    const links = destinations.map((destination, index) => {
      const capturePath = path.join(directory, `toc-${index}.png`);
      fs.writeFileSync(capturePath, samePngBytes);
      const scrollY = 30 + index;
      const trace = pointerTrace(10 + index, 20 + index * 10, scrollY);
      return {
        destination,
        hash: destination,
        scrollY,
        capturePath,
        captureSha256: sha256File(capturePath),
        targetVisible: true,
        hashBefore: index === 0 ? "" : (destinations[index - 1] ?? ""),
        hashAfter: destination,
        frame: { generation: 4, contentHeight: 2000, scrollY },
        pointerTrace: trace,
        sourceSha256: sha256File(fixture),
      };
    });
    const state = { tag: "A", text: "目次" };
    const operationEvidence: Record<string, JsonValue> = {
      schema: "krr-html84-operation-evidence-v1",
      kind: "navigation-all-pointer-clicks",
      status: "observed",
      sourceSha256Before: sha256File(fixture),
      sourceSha256After: sha256File(fixture),
      preFrame: { generation: 1, scrollY: 0 },
      postFrame: { generation: 20, scrollY: 33 },
      target: {
        selector: ".sidebar .toc-item[href^='#']",
        nodeId: 5,
        visible: true,
      },
      state: { before: state, after: state },
      steps: links.flatMap((link) => link.pointerTrace),
      delivery: "session-load",
      links,
    };
    const { report, expected } = strictCatalogCaptureReport({
      directory,
      fixture,
      caseId: "navigation",
      boundaryState: "all-toc-links",
      operationKind: "navigation-all-pointer-clicks",
      targetSelector: ".sidebar .toc-item[href^='#']",
      state,
      operationEvidence,
    });
    const writeAndRead = (value: Record<string, JsonValue>): void => {
      fs.writeFileSync(reportPath, JSON.stringify(value));
      expect(readKrrDynamicCapture(reportPath, expected).status).toBe("observed");
    };
    const clone = (): Record<string, JsonValue> => JSON.parse(JSON.stringify(report));
    const cloneLinks = (): Record<string, JsonValue>[] =>
      JSON.parse(JSON.stringify(links)) as Record<string, JsonValue>[];
    const at = (items: Record<string, JsonValue>[], index: number): Record<string, JsonValue> => {
      const item = items[index];
      if (item === undefined) throw new Error(`missing link fixture at ${index}`);
      return item;
    };
    try {
      expect(new Set(links.map((link) => link.captureSha256)).size).toBe(1);
      writeAndRead(report);
      const unknownReason = "The independent resource inventory is incomplete";
      const unknownReport = unknownCaptureWithObservedEvidence({
        report: clone(),
        operationEvidence,
        operationKind: "navigation-all-pointer-clicks",
        unknownReason,
      });
      unknownReport.resourceProvenance = { inventoryComplete: false, requests: [] };
      unknownReport.fontProvenance = [];
      fs.writeFileSync(reportPath, JSON.stringify(unknownReport));
      const observedUnknown = readKrrDynamicCapture(reportPath, expected);
      expect(observedUnknown.status).toBe("unknown");
      if (observedUnknown.status === "unknown")
        expect(observedUnknown.observedOperationEvidence).toEqual(operationEvidence);
      const wrongTarget = JSON.parse(JSON.stringify(unknownReport)) as Record<string, JsonValue>;
      wrongTarget.observedOperationEvidence = {
        ...operationEvidence,
        target: { selector: "#wrong", nodeId: 5, visible: true },
      };
      fs.writeFileSync(reportPath, JSON.stringify(wrongTarget));
      expect(() => readKrrDynamicCapture(reportPath, expected)).toThrow();
      const invalid = [
        ...invalidOperationStatusEvidence(operationEvidence).map(
          (invalidStatus) => (candidate: Record<string, JsonValue>) => {
            candidate.operationEvidence = invalidStatus;
          },
        ),
        (candidate: Record<string, JsonValue>) => {
          (candidate.operationEvidence as Record<string, JsonValue>).links = links.slice(0, 2);
        },
        (candidate: Record<string, JsonValue>) => {
          (candidate.operationEvidence as Record<string, JsonValue>).links = [...links].reverse();
        },
        (candidate: Record<string, JsonValue>) => {
          const next = cloneLinks();
          const pointerTrace = at(next, 0).pointerTrace;
          if (pointerTrace === undefined) throw new Error("missing link pointer trace");
          at(next, 1).pointerTrace = pointerTrace;
          (candidate.operationEvidence as Record<string, JsonValue>).links = next;
        },
        (candidate: Record<string, JsonValue>) => {
          const next = cloneLinks();
          const capturePath = at(next, 0).capturePath;
          if (capturePath === undefined) throw new Error("missing link capture path");
          at(next, 1).capturePath = capturePath;
          (candidate.operationEvidence as Record<string, JsonValue>).links = next;
        },
        (candidate: Record<string, JsonValue>) => {
          const next = cloneLinks();
          at(next, 0).hashAfter = "#wrong";
          (candidate.operationEvidence as Record<string, JsonValue>).links = next;
        },
        (candidate: Record<string, JsonValue>) => {
          const next = cloneLinks();
          at(next, 1).captureSha256 = "f".repeat(64);
          (candidate.operationEvidence as Record<string, JsonValue>).links = next;
        },
        (candidate: Record<string, JsonValue>) => {
          const next = cloneLinks();
          at(next, 2).frame = { generation: 0, contentHeight: 2000, scrollY: 32 };
          (candidate.operationEvidence as Record<string, JsonValue>).links = next;
        },
        (candidate: Record<string, JsonValue>) => {
          const next = cloneLinks();
          at(next, 0).sourceSha256 = "f".repeat(64);
          (candidate.operationEvidence as Record<string, JsonValue>).links = next;
        },
        (candidate: Record<string, JsonValue>) => {
          (candidate.operationEvidence as Record<string, JsonValue>).steps = [];
        },
      ];
      for (const mutate of invalid) {
        const candidate = clone();
        mutate(candidate);
        fs.writeFileSync(reportPath, JSON.stringify(candidate));
        expect(() => readKrrDynamicCapture(reportPath, expected)).toThrow();
      }
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
}
