import type { JsonValue } from "./dynamic-state";
import {
  assertIdentity,
  assertImages,
  assertScrollGroups,
  parseTrusted,
} from "./stage-score-compare-image-contract";
import {
  REQUIRED_PHASES,
  type StageViewport,
  strictText,
} from "./stage-score-html84condition-identity";
import { parseStage90, type Stage90Manifest } from "./stage-score-stage90manifest";
import type { TrustedPerformance } from "./stage-score-strict-html84chrome-receipt";
import { finite, positiveNumber, record } from "./stage-score-strict-html84krr-receipt";
export function assertStrictImageDimensions(
  image: { [key: string]: JsonValue },
  expectation: { [key: string]: JsonValue },
  referencePath: string,
  candidatePath: string,
): void {
  const expectedViewport = strictViewport(expectation.viewport, "trusted viewport");
  const actualViewport = strictViewport(image.viewport, "image viewport");
  if (
    actualViewport.width !== expectedViewport.width ||
    actualViewport.height !== expectedViewport.height ||
    actualViewport.scale !== expectedViewport.scale
  )
    throw new Error(`image viewport differs: ${strictText(image.key, "image key")}`);
  const expectedWidth = expectedViewport.width * expectedViewport.scale;
  const expectedHeight = expectedViewport.height * expectedViewport.scale;
  if (!Number.isInteger(expectedWidth) || !Number.isInteger(expectedHeight))
    throw new Error(
      `viewport pixel dimensions are not integral: ${strictText(image.key, "image key")}`,
    );
  for (const [label, pathname] of [
    ["reference", referencePath],
    ["candidate", candidatePath],
  ] as const) {
    const dimensions = pngDimensions(pathname);
    if (dimensions.width !== expectedWidth || dimensions.height !== expectedHeight)
      throw new Error(
        `${label} PNG dimensions differ from viewport: ${strictText(image.key, "image key")}`,
      );
  }
}
function strictViewport(value: JsonValue | undefined, name: string): StageViewport {
  if (!record(value)) throw new Error(`invalid ${name}`);
  return {
    width: positiveNumber(value.width, `${name} width`),
    height: positiveNumber(value.height, `${name} height`),
    scale: positiveNumber(value.scale, `${name} scale`),
  };
}
function pngDimensions(pathname: string): { width: number; height: number } {
  const result = Bun.spawnSync(["magick", "identify", "-format", "%w %h", pathname]);
  if (result.exitCode !== 0) throw new Error(`PNG dimensions unavailable: ${pathname}`);
  const values = new TextDecoder().decode(result.stdout).trim().split(/\s+/).map(Number);
  const width = values.at(0);
  const height = values.at(1);
  if (
    width === undefined ||
    height === undefined ||
    !Number.isInteger(width) ||
    !Number.isInteger(height)
  )
    throw new Error(`invalid PNG dimensions: ${pathname}`);
  return { width, height };
}
export function assertReportedScore(
  image: { [key: string]: JsonValue },
  rmse: number,
  mae: number,
): void {
  const reportedRmse = finite(image.rmseScore, "reported RMSE score");
  const reportedMae = finite(image.maeScore, "reported MAE score");
  if (Math.abs(reportedRmse - rmse) > 1e-9 || Math.abs(reportedMae - mae) > 1e-9)
    throw new Error(
      `reported score differs from PNG recomputation: ${strictText(image.key, "image key")}`,
    );
}
export function assertStage90Manifest(value: JsonValue, trustedValue: JsonValue): void {
  const manifest = parseStage90(value);
  const trusted = parseTrusted(trustedValue);
  assertIdentity(manifest, trusted);
  assertImages(manifest.images, trusted);
  assertScrollGroups(manifest.images, trusted.images);
  assertPerformance(manifest.performance, trusted.performance);
}
function assertPerformance(
  actual: Stage90Manifest["performance"],
  trusted: TrustedPerformance,
): void {
  if (actual.environment !== trusted.environment || actual.conditionId !== trusted.conditionId)
    throw new Error("performance measurement conditions differ");
  if (
    actual.phases.length !== REQUIRED_PHASES.length ||
    new Set(actual.phases.map((phase) => phase.name)).size !== actual.phases.length
  )
    throw new Error("performance phases incomplete or duplicated");
  for (const name of REQUIRED_PHASES) {
    const phase = actual.phases.find((item) => item.name === name);
    const expected = trusted.phases.find((item) => item.name === name);
    if (
      !phase ||
      !expected ||
      !Number.isInteger(phase.measurementPairs) ||
      phase.measurementPairs < 1
    )
      throw new Error(`performance phase missing: ${name}`);
    if (
      phase.baselineMs !== expected.baselineMs ||
      phase.baselineMemoryBytes !== expected.baselineMemoryBytes ||
      phase.observedMs !== expected.observedMs ||
      phase.observedMemoryBytes !== expected.observedMemoryBytes ||
      phase.measurementPairs !== expected.measurementPairs
    )
      throw new Error(`performance differs from measured evidence: ${name}`);
    if (
      !positive(phase.observedMs) ||
      !positive(phase.baselineMs) ||
      !positive(phase.observedMemoryBytes) ||
      !positive(phase.baselineMemoryBytes) ||
      phase.observedMs > phase.baselineMs ||
      phase.observedMemoryBytes > phase.baselineMemoryBytes
    )
      throw new Error(`performance regressed: ${name}`);
  }
}
function positive(value: number): boolean {
  return Number.isFinite(value) && value > 0;
}
