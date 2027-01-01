import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import type { AnonymousDocumentExpectations } from "./stage-score";
import {
  assertAnonymousFidelityResults,
  collectAnonymousFidelityFailures,
  loadCanonicalTrustedExpectations,
} from "./stage-score";
import { binary, expected, reference, source, viewport } from "./stage-score-fixture-expected";
export function registerCollectsEveryScrollFailure(): void {
  test("loader rejects a canonical source file changed after its manifest was captured", () => {
    const temporary = fs.mkdtempSync(path.join(os.tmpdir(), "stage90-source-change-"));
    const reportPath = path.join(temporary, "scroll.json");
    const sourcePath = path.join(temporary, "source.html");
    fs.writeFileSync(sourcePath, "<html>captured</html>");
    const capturedSha256 = sha256File(sourcePath);
    fs.writeFileSync(sourcePath, "<html>changed</html>");
    fs.writeFileSync(
      reportPath,
      JSON.stringify({
        htmlPath: sourcePath,
        htmlSha256: capturedSha256,
        viewport: { width: 1280, height: 900, scale: 1 },
        maxScrollY: 1,
        scrolls: [{ name: "0", actual: 0, capturePath: "scroll/000.png" }],
      }),
    );
    const performancePath = path.join(temporary, "performance.json");
    fs.writeFileSync(performancePath, JSON.stringify({ performance: {} }));
    try {
      expect(() =>
        loadCanonicalTrustedExpectations(
          "tests/fixtures/html/feature-catalog.json",
          [reportPath],
          [],
          binary,
          performancePath,
        ),
      ).toThrow("canonical source file changed");
    } finally {
      fs.rmSync(temporary, { recursive: true, force: true });
    }
  });
  test("collects every score and scroll failure without stopping at the first image", () => {
    const expectations: AnonymousDocumentExpectations = {
      profile: "stage90-anonymous-document",
      sourceSha256: source,
      binarySha256: binary,
      images: expected.images.map((image) => ({ ...image, kind: "scroll" as const })),
      viewports: [{ viewport, maxScrollY: 100, scrollKeys: ["0", "100"], tocKeys: [] }],
      performance: {
        environment: "ci",
        conditionId: "fixture",
        phases: expected.performance.phases,
      },
    };
    const results = {
      htmlSha256: source,
      binarySha256: binary,
      results: [
        {
          viewport,
          requested: 0,
          chromeScrollY: 0,
          krrScrollY: 1,
          referenceSha256: reference,
          score: { score: 89 },
        },
        {
          viewport,
          requested: 1e9,
          chromeScrollY: 100,
          krrScrollY: 99,
          referenceSha256: reference,
          score: { score: 89 },
        },
      ],
    };
    const failures = collectAnonymousFidelityFailures(results as JsonValue, expectations);
    expect(failures.filter((failure) => failure.kind === "score")).toHaveLength(2);
    expect(failures.filter((failure) => failure.kind === "scroll")).toHaveLength(2);
    expect(() => assertAnonymousFidelityResults(results as JsonValue, expectations)).toThrow(
      /scroll mismatch.*scroll mismatch/s,
    );
  });
}
