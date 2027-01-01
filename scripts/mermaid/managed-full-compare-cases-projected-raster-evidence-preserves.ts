import { expect, test } from "bun:test";
import { validGeometryEvidence } from "./managed-full-compare-fixture-valid-geometry-evidence";
import {
  nativePngPins,
  slugs,
  validateNativeGeometryEvidence,
} from "./managed-full-compare-fixture-valid-request";
import {
  parsePaintProjectedReferenceEvidence,
  validateLanguageScoreEvidence,
} from "./managed-full-compare-results";
export function registerProjectedRasterEvidencePreserves(): void {
  test("projected raster evidence preserves fixed-viewport history and requires current raw viewport pins", () => {
    const expected = slugs(59);
    expected[0] = "08-04-c4-component";
    const evidence = validGeometryEvidence(expected);
    const legacy = {
      ...evidence.geometry,
      browser: {
        version: "Chromium 156",
        executablePath: "/repo/chromium",
        executableSha256: "a".repeat(64),
        viewport: { width: 1520, height: 845, deviceScaleFactor: 1 },
      },
      pairs: evidence.geometry.pairs.map((pair) => ({
        ...pair,
        projectedReference: {
          svgPath: pair.projectedReference.svgPath,
          svgSha256: pair.projectedReference.svgSha256,
          pngPath: pair.projectedReference.pngPath,
          pngSha256: pair.projectedReference.pngSha256,
          width: pair.projectedReference.width,
          height: pair.projectedReference.height,
          graphicsElementCount: pair.projectedReference.graphicsElementCount,
          paintVisibilitySha256: pair.projectedReference.paintVisibilitySha256,
        },
      })),
    };
    expect(() => parsePaintProjectedReferenceEvidence(legacy)).not.toThrow();
    expect(() => validateNativeGeometryEvidence(expected, evidence, { geometry: legacy })).toThrow(
      "Formal comparison requires current raw viewport projection evidence",
    );
    const current = {
      ...legacy,
      browser: {
        version: "Chromium 156",
        executablePath: "/repo/chromium",
        executableSha256: "a".repeat(64),
        captureViewportPolicy:
          "browser-candidate-paint-projected-onto-official-geometry-raw-viewport-v2" as const,
        initialViewport: { width: 1520, height: 845, deviceScaleFactor: 1 },
      },
      pairs: legacy.pairs.map((pair) => ({
        ...pair,
        projectedReference: {
          ...pair.projectedReference,
          candidateCaptureViewport: { width: 320, height: 220, deviceScaleFactor: 1 as const },
          officialCaptureViewport: { width: 320, height: 220, deviceScaleFactor: 1 as const },
        },
      })),
    };
    expect(() => parsePaintProjectedReferenceEvidence(current)).not.toThrow();
    const mismatchedOfficial = {
      ...current,
      pairs: current.pairs.map((pair) => ({
        ...pair,
        projectedReference: {
          ...pair.projectedReference,
          officialCaptureViewport: { width: 319, height: 220, deviceScaleFactor: 1 as const },
        },
      })),
    };
    expect(() => parsePaintProjectedReferenceEvidence(mismatchedOfficial)).toThrow(
      "Official capture viewport differs from projected PNG dimensions",
    );
  });
  test("managed geometry evidence keeps structural mismatches as failed scores", () => {
    const expected = slugs(59);
    expected[0] = "08-04-c4-component";
    const evidence = validGeometryEvidence(expected, false);
    const result = validateLanguageScoreEvidence(
      "en",
      expected,
      evidence.scores,
      evidence.inventory,
      evidence.context,
      evidence.geometry,
      { role: "native-product", pngSha256BySlug: nativePngPins(expected) },
    );
    expect(result.accepted).toBe(false);
    expect(result.minimumScore).toBe(99);
    expect(result.scores[0]?.passed).toBe(false);
  });
  test("managed native validation records dimension failures without invented metrics", () => {
    const expected = slugs(59);
    const targetSlug = "08-04-c4-component";
    expected[0] = targetSlug;
    const evidence = validGeometryEvidence(expected);
    const failures = [
      {
        slug: targetSlug,
        reason: "paint-projected-raster-dimensions-differ",
        official: { width: 400, height: 605 },
        actual: { width: 398, height: 605 },
      },
    ] satisfies NonNullable<Parameters<typeof validateNativeGeometryEvidence>[2]>["knownFailures"];
    const dimensionFailure = failures[0];
    if (dimensionFailure === undefined) throw new Error("dimension failure fixture is missing");
    const result = validateNativeGeometryEvidence(expected, evidence, {
      scores: evidence.scores.slice(1),
      knownFailures: failures,
    });
    expect(result.accepted).toBe(false);
    expect(result.minimumScore).toBe(0);
    expect(result.fixtureCount).toBe(59);
    expect(result.scores.map((row) => row.slug)).toEqual(expected.slice(1));
    expect(result.failures).toEqual(failures);
    const allFailures = expected.map((slug) => ({
      slug,
      reason: "paint-projected-raster-dimensions-differ" as const,
      official: { width: 400, height: 605 },
      actual: { width: 398, height: 605 },
    }));
    const allFailedResult = validateNativeGeometryEvidence(expected, evidence, {
      scores: [],
      knownFailures: allFailures,
    });
    expect(allFailedResult.fixtureCount).toBe(59);
    expect(allFailedResult.accepted).toBe(false);
    expect(allFailedResult.scores).toEqual([]);
    expect(allFailedResult.failures).toEqual(allFailures);
    expect(() =>
      validateNativeGeometryEvidence(expected, evidence, {
        scores: evidence.scores.slice(1),
        knownFailures: [{ ...dimensionFailure, actual: { width: 400, height: 605 } }],
      }),
    ).toThrow();
    expect(() =>
      validateNativeGeometryEvidence(expected, evidence, {
        scores: evidence.scores.slice(2),
        knownFailures: [dimensionFailure, dimensionFailure],
      }),
    ).toThrow();
  });
}
