import fs from "node:fs";
import path from "node:path";
import type { CatalogCase } from "./feature-catalog";
import { sha256File } from "./reference-capture";
import type { requiredStageScoreTuples } from "./stage-score-suite";
import {
  type JsonObject,
  type Viewport,
  viewportPng,
} from "./stage-score-suite-fixture-navigation-link-fixtures";
import { operationFixture } from "./stage-score-suite-fixture-operation";
import { operationFinalFrame } from "./stage-score-suite-fixture-operation-final-frame";
export function stageScoreImages(
  temporary: string,
  viewport: Viewport,
  sourceRoot: string,
  entry: CatalogCase,
  index: number,
  operations: ReturnType<typeof requiredStageScoreTuples>,
  state: string,
  binarySha: string,
) {
  const png = viewportPng(temporary, viewport);
  const pngSha = sha256File(png);
  const sourceSha = sha256File(path.resolve(sourceRoot, entry.fixture));
  const nonce = `00000000-0000-4000-8000-${index.toString(16).padStart(12, "0")}`;
  const operation = operations.find(
    (tuple) =>
      tuple.caseId === entry.id &&
      tuple.state === state &&
      tuple.viewport.width === viewport.width &&
      tuple.viewport.height === viewport.height &&
      tuple.viewport.scale === viewport.scale,
  );
  if (!operation) throw new Error(`missing test operation ${entry.id}/${state}`);
  const operationEvidence = operationFixture(
    operation.operationKind,
    operation.targetSelector,
    sourceSha,
    png,
    index,
    temporary,
    viewport.height,
  );
  const operationFrame = operationFinalFrame(operationEvidence);
  const actualScrollY = operationFrame.scrollY;
  const key = `${entry.id}/${viewport.width}x${viewport.height}@${viewport.scale}/${state}/scroll/${actualScrollY}`;
  const evidencePath = path.join(
    temporary,
    `${entry.id}-${viewport.width}x${viewport.height}-${state}.json`,
  );
  const evidence: JsonObject = {
    status: "matched",
    sourceSha256: sourceSha,
    binarySha256: binarySha,
    caseId: entry.id,
    state,
    actualScrollY,
    maxScrollY: Math.max(actualScrollY, 0),
    targetVisible: true,
    nonce,
    candidateSha256: pngSha,
    key,
    kind: "scroll",
    viewport,
    requestedY: actualScrollY,
    observedHash: "#target",
  };
  fs.writeFileSync(evidencePath, JSON.stringify(evidence));
  const image: JsonObject = {
    key,
    caseId: entry.id,
    state,
    kind: "scroll",
    actualScrollY,
    maxScrollY: Math.max(actualScrollY, 0),
    requestedY: actualScrollY,
    viewportHeight: viewport.height,
    viewport,
    sourceSha256: sourceSha,
    binarySha256: binarySha,
    targetVisible: true,
    nonce,
    observedHash: "#target",
    referencePath: png,
    referenceSha256: pngSha,
    candidatePath: png,
    candidateSha256: pngSha,
    rmseScore: 100,
    maeScore: 100,
    operationEvidencePath: evidencePath,
    operationEvidenceSha256: sha256File(evidencePath),
    operationState: "matched",
    evidenceId: `evidence-${index}`,
  };
  const images = [image];
  if (actualScrollY > 0) {
    const topKey = `${entry.id}/${viewport.width}x${viewport.height}@${viewport.scale}/${state}/scroll/0`;
    const topEvidencePath = path.join(temporary, `${entry.id}-${index}-scroll-top.json`);
    fs.writeFileSync(
      topEvidencePath,
      JSON.stringify({
        ...evidence,
        actualScrollY: 0,
        requestedY: 0,
        key: topKey,
        candidateSha256: pngSha,
      }),
    );
    images.unshift({
      ...image,
      key: topKey,
      actualScrollY: 0,
      requestedY: 0,
      operationEvidencePath: topEvidencePath,
      operationEvidenceSha256: sha256File(topEvidencePath),
      evidenceId: `evidence-${index}-scroll-top`,
    });
  }
  const performance: JsonObject = {
    environment: "test",
    conditionId: operation.conditionId,
    phases: ["cold", "warm", "re-display", "full-Y", "post-operation"].map((name) => ({
      name,
      observedMs: 1,
      baselineMs: 1,
      observedMemoryBytes: 1,
      baselineMemoryBytes: 1,
      measurementPairs: 1,
    })),
  };
  const manifest: JsonObject = {
    profile: "stage90",
    threshold: 90,
    sourceSha256: sourceSha,
    binarySha256: binarySha,
    images,
    tocKeys: [],
    performance,
  };

  return {
    png,
    pngSha,
    sourceSha,
    nonce,
    operation,
    operationEvidence,
    operationFrame,
    actualScrollY,
    manifest,
  };
}
