import fs from "node:fs";
import path from "node:path";
import { expect } from "playwright/test";
import { NATIVE_FRAME_TARGETS, scoreNativeFramePaintProjection } from "./native-frame-evidence";
import { rasterizePaintProjectedReferenceBatch } from "./neutral-svg-browser-rasterizer";
import { MagickOps } from "./reference_image_ops";
import type { ProjectionRun } from "./reference-svg-geometry-browser-font-isolation-input";
import {
  createNativeShapeBridgeFixture,
  type PaintProjectionScoreCase,
  projectionOutput,
  requirePaintProjectionObservation,
} from "./reference-svg-geometry-browser-native-shape-bridge-fixture";
import { invalidProjectionInput } from "./reference-svg-geometry-browser-projection-fixture";
export function projectedScore(run: ProjectionRun, item: PaintProjectionScoreCase) {
  const result = requirePaintProjectionObservation(run.observation);
  const score = result.magick.comparePaintProjectedImages(
    result.projectedReferencePngPath,
    item.pngPath(result.fixture),
    result.projectedDirectory,
    item.label,
  ).score;
  if (item.passes) {
    expect(score).toBe(100);
    expect(
      result.magick.compareNormalizedError(
        "RMSE",
        result.fixture.input.officialPngPath,
        result.fixture.input.candidatePngPath,
      ),
    ).toBeGreaterThan(0);
  } else {
    expect(score).toBeLessThan(99);
  }
}
export function neutralRaster(run: ProjectionRun) {
  const result = requirePaintProjectionObservation(run.observation);
  expect(
    result.magick.compareGeometryImages(
      result.neutralOfficialPngPath,
      result.neutralCandidatePngPath,
      result.neutralDirectory,
      result.fixture.input.slug,
    ).fullCanvasScore,
  ).toBe(100);
}
export async function orderedProjection(run: ProjectionRun) {
  const current = requirePaintProjectionObservation(run.observation);
  const output = path.join(path.dirname(current.projectedDirectory), "parallel-order");
  const inputs = ["parallel-first", "parallel-second"].map((slug) =>
    projectionOutput(current.fixture.input, output, slug),
  );
  run.pendingProjection = rasterizePaintProjectedReferenceBatch(inputs, output, "dark");
  const result = await run.pendingProjection;
  expect(result.records.map((record) => record.slug)).toEqual(inputs.map((input) => input.slug));
  const singleton = fs.readFileSync(current.projectedReferencePngPath);
  for (const record of result.records) {
    expect(fs.readFileSync(record.projectedReferencePngPath)).toEqual(singleton);
  }
}
export async function drainProjection(run: ProjectionRun) {
  const current = requirePaintProjectionObservation(run.observation);
  const root = path.dirname(current.projectedDirectory);
  const output = path.join(root, "parallel-drain");
  const invalid = invalidProjectionInput(root, output, "invalid-drain");
  const valid = projectionOutput(current.fixture.input, output, "valid-drain");
  run.pendingProjection = rasterizePaintProjectedReferenceBatch([invalid, valid], output, "dark");
  await expect(run.pendingProjection).rejects.toThrow(
    "Paint projection cannot map an SVG reference ID",
  );
  expect(fs.readFileSync(valid.outputPngPath)).toEqual(
    fs.readFileSync(current.projectedReferencePngPath),
  );
}
export async function failedProjection(run: ProjectionRun) {
  const current = requirePaintProjectionObservation(run.observation);
  const root = path.dirname(current.projectedDirectory);
  const output = path.join(root, "parallel-errors");
  const inputs = ["invalid-first", "invalid-second"].map((slug) =>
    invalidProjectionInput(root, output, slug),
  );
  run.pendingProjection = rasterizePaintProjectedReferenceBatch(inputs, output, "dark");
  const error: unknown = await run.pendingProjection.catch((reason: unknown) => reason);
  expect(error).toBeInstanceOf(AggregateError);
  if (!(error instanceof AggregateError)) throw new Error("Expected both projection errors");
  expect(error.errors).toHaveLength(inputs.length);
  for (const reason of error.errors) {
    expect(String(reason)).toContain("Paint projection cannot map an SVG reference ID");
  }
}
export async function shapeBridge(run: ProjectionRun) {
  const currentObservation = requirePaintProjectionObservation(run.observation);
  const fixtureRoot = path.dirname(currentObservation.projectedDirectory);
  const bridgeRoot = path.join(fixtureRoot, "native-shape-bridge");
  fs.mkdirSync(bridgeRoot, { recursive: true, mode: 0o700 });
  const bridge = createNativeShapeBridgeFixture(currentObservation.fixture);
  run.pendingScore = scoreNativeFramePaintProjection(
    bridge.pairs,
    bridge.evidence,
    bridgeRoot,
    "dark",
    new MagickOps(path.join(fixtureRoot, "bridge-magick"), null, "dark"),
  );
  const result = await run.pendingScore;
  expect([...result.scores.keys()]).toEqual([...NATIVE_FRAME_TARGETS]);
  for (const [slug, score] of result.scores) {
    if (bridge.alteredPngs.has(slug)) expect(score.score, slug).toBeLessThan(99);
    else expect(score.score, slug).toBe(100);
  }
}
