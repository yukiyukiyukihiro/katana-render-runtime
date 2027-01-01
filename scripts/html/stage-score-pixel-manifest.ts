import { expect } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { sha256File } from "./reference-capture";
import { binary, source } from "./stage-score-fixture-expected";
import { strictPerformance } from "./stage-score-fixture-strict-chrome-receipt";
export function pixelManifest() {
  const temporary = fs.mkdtempSync(path.resolve("tmp/stage90-strict-"));
  const png = path.join(temporary, "reference-1280x100.png");
  const pngResult = Bun.spawnSync(["magick", "-size", "1280x100", "xc:white", png]);
  expect(pngResult.exitCode).toBe(0);
  const evidencePath = path.join(temporary, "operation.json");
  const sourceSha = source;
  const evidence = {
    status: "matched",
    sourceSha256: sourceSha,
    binarySha256: binary,
    caseId: "case",
    state: "initial",
    targetId: "target",
    actualScrollY: 0,
    maxScrollY: 0,
    targetVisible: true,
    nonce: "nonce-1",
    candidateSha256: sha256File(png),
    key: "case/1280x100@1/initial/scroll/0",
    kind: "scroll",
    viewport: { width: 1280, height: 100, scale: 1 },
    requestedY: 0,
    observedHash: "#target",
  };
  fs.writeFileSync(evidencePath, JSON.stringify(evidence));
  const image = {
    key: "case/1280x100@1/initial/scroll/0",
    caseId: "case",
    state: "initial",
    kind: "scroll",
    actualScrollY: 0,
    maxScrollY: 0,
    requestedY: 0,
    viewportHeight: 100,
    viewport: { width: 1280, height: 100, scale: 1 },
    sourceSha256: sourceSha,
    binarySha256: binary,
    targetId: "target",
    targetVisible: true,
    nonce: "nonce-1",
    observedHash: "#target",
    referencePath: png,
    referenceSha256: sha256File(png),
    candidatePath: png,
    candidateSha256: sha256File(png),
    rmseScore: 100,
    maeScore: 100,
    operationEvidencePath: evidencePath,
    operationEvidenceSha256: sha256File(evidencePath),
    operationState: "matched",
    evidenceId: "evidence-1",
  };
  const manifest = {
    profile: "stage90",
    threshold: 90,
    sourceSha256: sourceSha,
    binarySha256: binary,
    images: [image],
    performance: strictPerformance(),
  };
  const trusted = {
    profile: "stage90",
    threshold: 90,
    sourceSha256: sourceSha,
    binarySha256: binary,
    images: [image],
    tocKeys: [],
    performance: strictPerformance(),
  };

  return { temporary, png, evidencePath, evidence, image, manifest, trusted };
}
