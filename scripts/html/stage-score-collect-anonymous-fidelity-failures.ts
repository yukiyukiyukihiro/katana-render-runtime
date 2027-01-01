import type { JsonValue } from "./dynamic-state";
import { STAGE90_THRESHOLD } from "./stage-score-html84condition-identity";
import type {
  TrustedImageExpectation,
  TrustedPerformance,
  TrustedStage90Expectations,
} from "./stage-score-strict-html84chrome-receipt";
import { record } from "./stage-score-strict-html84krr-receipt";
import type {
  AnonymousDocumentExpectations,
  AnonymousFidelityFailure,
} from "./stage-score-strict-stage90manifest";
export function anonymousExpectationsAsTrusted(
  expectations: AnonymousDocumentExpectations,
): TrustedStage90Expectations {
  return {
    profile: "stage90",
    threshold: STAGE90_THRESHOLD,
    sourceSha256: expectations.sourceSha256,
    binarySha256: expectations.binarySha256,
    images: expectations.images,
    tocKeys: expectations.images.filter((image) => image.kind === "toc").map((image) => image.key),
    performance: expectations.performance ?? missingAnonymousPerformance(),
  };
}
export function collectAnonymousFidelityFailures(
  resultsValue: JsonValue,
  expectations: AnonymousDocumentExpectations,
): AnonymousFidelityFailure[] {
  const failures: AnonymousFidelityFailure[] = [];
  if (!record(resultsValue) || !Array.isArray(resultsValue.results)) {
    return [{ kind: "inventory", key: "results", message: "invalid anonymous fidelity results" }];
  }
  if (resultsValue.htmlSha256 !== expectations.sourceSha256)
    failures.push({
      kind: "provenance",
      key: "htmlSha256",
      message: "anonymous source SHA differs",
    });
  if (resultsValue.binarySha256 !== expectations.binarySha256)
    failures.push({
      kind: "provenance",
      key: "binarySha256",
      message: "anonymous binary SHA differs",
    });

  const expected = expectations.images.filter((image) => image.kind === "scroll");
  const seen = new Set<string>();
  if (resultsValue.results.length !== expected.length)
    failures.push({
      kind: "inventory",
      key: "results",
      message: `anonymous fidelity scroll results incomplete: ${resultsValue.results.length}/${expected.length}`,
    });
  for (const result of resultsValue.results)
    failures.push(...collectAnonymousResultFailures(result, expected, seen));
  for (const image of expected)
    if (!seen.has(image.key))
      failures.push({
        kind: "inventory",
        key: image.key,
        message: `missing anonymous result: ${image.key}`,
      });
  return failures;
}
function collectAnonymousResultFailures(
  result: JsonValue,
  expected: TrustedImageExpectation[],
  seen: Set<string>,
): AnonymousFidelityFailure[] {
  if (!record(result) || !record(result.viewport) || !record(result.score))
    return [
      { kind: "inventory", key: "invalid-result", message: "invalid anonymous fidelity result" },
    ];
  const viewportValue = result.viewport;
  if (!record(viewportValue))
    return [
      { kind: "inventory", key: "invalid-viewport", message: "invalid anonymous result viewport" },
    ];
  const viewport = viewportValue;
  const actualY = typeof result.chromeScrollY === "number" ? result.chromeScrollY : Number.NaN;
  const requested = typeof result.requested === "number" ? result.requested : Number.NaN;
  const name =
    requested === 1e9
      ? "bottom"
      : Number.isFinite(requested)
        ? String(requested)
        : "invalid-request";
  const image = expected.find(
    (entry) =>
      entry.viewport.width === viewport.width &&
      entry.viewport.height === viewport.height &&
      entry.key.endsWith(`/scroll/${name}`),
  );
  const key = image?.key ?? `${viewport.width}x${viewport.height}/scroll/${name}`;
  if (!image || image.actualScrollY !== actualY)
    return [{ kind: "inventory", key, message: `anonymous result has no canonical image: ${key}` }];
  return collectAnonymousImageFailures(result, image, actualY, seen);
}
function missingAnonymousPerformance(): TrustedPerformance {
  throw new Error("anonymous expectations have no measured performance evidence");
}
function collectAnonymousImageFailures(
  result: { [key: string]: JsonValue },
  image: TrustedImageExpectation,
  actualY: number,
  seen: Set<string>,
): AnonymousFidelityFailure[] {
  const failures: AnonymousFidelityFailure[] = [];
  if (seen.has(image.key))
    failures.push({
      kind: "inventory",
      key: image.key,
      message: `duplicate anonymous result: ${image.key}`,
    });
  seen.add(image.key);
  if (result.referenceSha256 !== image.referenceSha256)
    failures.push({
      kind: "reference",
      key: image.key,
      message: `anonymous reference differs: ${image.key}`,
    });
  const score =
    record(result.score) && typeof result.score.score === "number"
      ? result.score.score
      : Number.NaN;
  if (!Number.isFinite(score) || score < STAGE90_THRESHOLD)
    failures.push({
      kind: "score",
      key: image.key,
      message: `anonymous fidelity score below 90: ${image.key} (${score})`,
    });
  if (result.krrScrollY !== actualY)
    failures.push({
      kind: "scroll",
      key: image.key,
      message: `anonymous scroll mismatch: ${image.key} (Chrome ${actualY}, KRR ${String(result.krrScrollY)})`,
    });
  return failures;
}
