import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import {
  readMathJaxAuditEvidence,
  validateMathJaxAuditEvidence,
} from "./runtime-mathjax-audit-evidence";
import {
  currentReceipt,
  directory,
  objectSchema,
  objectsSchema,
  root,
} from "./runtime-mathjax-audit-evidence-fixture-current-receipt";
import { mutations } from "./runtime-mathjax-audit-evidence-fixture-mutations";
import {
  inputs,
  record,
  verifyMathJaxToolDependencies,
} from "./runtime-mathjax-audit-evidence-inputs";
import { inspectUnusedBiomeReport } from "./runtime-unused-biome";
import { readMathJaxOwnedAuditEvidence } from "./runtime-unused-mathjax";
export function registerMapSourceMapAsset(): void {
  test("invalid envelope and absent prepared evidence fail without acquisition", () => {
    for (const value of [
      null,
      {},
      [],
      { schema: "krr-mathjax-owned-evidence-v1", status: "completed" },
    ])
      expect(() => validateMathJaxAuditEvidence(root, value)).toThrow();
    expect(() => readMathJaxAuditEvidence(directory)).toThrow();
    expect(fs.readdirSync(directory)).toHaveLength(0);
  });
  test.each(["fdir", "picomatch", "@types/resolve"])(
    "actual tool dependency closure rejects omitted %s package pins",
    (name) => {
      const records = inputs(root);
      const ending = path.join("node_modules", name, "package.json");
      const remaining = records.filter((pin) => !pin.path.endsWith(ending));
      expect(remaining.length).toBeLessThan(records.length);
      expect(() => verifyMathJaxToolDependencies(remaining)).toThrow("absent from physical pins");
    },
  );
  test.each(mutations)("actual evidence rejects mutated %s", (_name, mutate) => {
    const receipt = currentReceipt();
    mutate(receipt);
    expect(() => validateMathJaxAuditEvidence(root, receipt)).toThrow();
  });
  test.each(["map", "sourceMapAsset", "modules"])(
    "physical inspection consumer rejects actual %s transport drift",
    (field) => {
      const evidence = readMathJaxAuditEvidence(root);
      const inspection = objectSchema.parse(
        JSON.parse(fs.readFileSync(path.join(evidence.directory, "inspection.json"), "utf8")),
      );
      if (field === "map") {
        const output = objectSchema.parse(inspection.output);
        output.map = {};
        inspection.output = output;
      } else inspection[field] = [];
      expect(() =>
        readMathJaxOwnedAuditEvidence(root, evidence.directory, inspection, {
          diagnostics: inspectUnusedBiomeReport(
            JSON.parse(
              fs.readFileSync(path.join(evidence.directory, "mathjax-owned-raw.json"), "utf8"),
            ),
            evidence.report.diagnosticExit,
          ),
          exit: evidence.report.diagnosticExit,
          codeSha256: evidence.report.sourceSha256,
        }),
      ).toThrow();
    },
  );
  test("actual NewCM font metadata and SVG module belong to acquisition pins", () => {
    const pins = inputs(root);
    for (const relative of ["package.json", "mjs/svg.js"]) {
      const file = path.join(root, "node_modules/@mathjax/mathjax-newcm-font", relative);
      expect(pins).toContainEqual(record(file));
    }
  });
  test.each(["package.json", "mjs/svg.js"])(
    "current evidence rejects omitted NewCM font %s acquisition pins",
    (relative) => {
      const value = currentReceipt();
      const file = path.join(root, "node_modules/@mathjax/mathjax-newcm-font", relative);
      for (const field of ["inputsBefore", "inputsAfter"]) {
        const pins = objectsSchema.parse(value[field]);
        const remaining = pins.filter((pin) => pin.path !== file);
        expect(remaining).toHaveLength(pins.length - 1);
        value[field] = remaining;
      }
      expect(() => validateMathJaxAuditEvidence(root, value)).toThrow("input drift");
    },
  );
}
