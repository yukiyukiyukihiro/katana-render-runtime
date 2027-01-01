import type { JsonValue } from "./dynamic-state";
import { STAGE90_THRESHOLD, type StageViewport } from "./stage-score-html84condition-identity";
import {
  parseTrustedImage,
  parseTrustedPerformance,
  type Stage90Manifest,
  sha,
  text,
} from "./stage-score-stage90manifest";
import type {
  StageImageResult,
  TrustedImageExpectation,
  TrustedStage90Expectations,
} from "./stage-score-strict-html84chrome-receipt";
import { record } from "./stage-score-strict-html84krr-receipt";
export function assertIdentity(
  manifest: Stage90Manifest,
  trusted: TrustedStage90Expectations,
): void {
  if (
    manifest.sourceSha256 !== trusted.sourceSha256 ||
    manifest.binarySha256 !== trusted.binarySha256
  )
    throw new Error("stage provenance differs from trusted expectation");
}
export function parseTrusted(value: JsonValue): TrustedStage90Expectations {
  if (
    !record(value) ||
    value.profile !== "stage90" ||
    value.threshold !== 90 ||
    !Array.isArray(value.images) ||
    !Array.isArray(value.tocKeys) ||
    !record(value.performance)
  )
    throw new Error("invalid trusted expectation");
  return {
    profile: "stage90",
    threshold: 90,
    sourceSha256: sha(value.sourceSha256, "trusted source SHA"),
    binarySha256: sha(value.binarySha256, "trusted binary SHA"),
    images: value.images.map(parseTrustedImage),
    tocKeys: value.tocKeys.map((key) => text(key, "TOC key")),
    performance: parseTrustedPerformance(value.performance),
  };
}
export function assertImages(
  images: StageImageResult[],
  trusted: TrustedStage90Expectations,
): void {
  const expected = new Map(trusted.images.map((image) => [image.key, image]));
  const actual = new Set(images.map((image) => image.key));
  if (expected.size === 0 || expected.size !== trusted.images.length)
    throw new Error("trusted image coverage is empty or duplicated");
  if (actual.size !== images.length || actual.size !== expected.size)
    throw new Error("stage90 image coverage is incomplete or duplicated");
  for (const image of images) {
    const reference = expected.get(image.key);
    if (!reference) throw new Error(`unexpected stage90 image: ${image.key}`);
    compareImageContract(image, reference, trusted.binarySha256);
  }
  const toc = new Set(trusted.tocKeys);
  if (toc.size !== trusted.tocKeys.length) throw new Error("duplicate trusted TOC key");
  for (const key of toc) {
    const image = images.find((entry) => entry.key === key);
    if (image?.kind !== "toc" || !image.targetVisible) throw new Error(`missing TOC image: ${key}`);
  }
}
function compareImageContract(
  image: StageImageResult,
  expected: TrustedImageExpectation,
  binarySha: string,
): void {
  if (
    image.caseId !== expected.caseId ||
    image.state !== expected.state ||
    image.kind !== expected.kind ||
    image.viewport.width !== expected.viewport.width ||
    image.viewport.height !== expected.viewport.height ||
    image.viewport.scale !== expected.viewport.scale ||
    image.actualScrollY !== expected.actualScrollY ||
    image.maxScrollY !== expected.maxScrollY ||
    image.viewportHeight !== expected.viewportHeight
  )
    throw new Error(`stage image contract differs: ${image.key}`);
  if (image.actualScrollY < 0 || image.actualScrollY > image.maxScrollY)
    throw new Error(`invalid scroll position: ${image.key}`);
  if (
    image.rmseScore < STAGE90_THRESHOLD ||
    image.maeScore < STAGE90_THRESHOLD ||
    image.rmseScore > 100 ||
    image.maeScore > 100
  )
    throw new Error(`stage90 image score invalid: ${image.key}`);
  if (!image.targetVisible || image.operationState !== "matched")
    throw new Error(`stage operation state is not matched: ${image.key}`);
  if (
    image.sourceSha256 !== expected.sourceSha256 ||
    image.referenceSha256 !== expected.referenceSha256 ||
    image.binarySha256 !== binarySha
  )
    throw new Error(`stage90 provenance differs: ${image.key}`);
}
export function viewportKey(viewport: StageViewport): string {
  return `${viewport.width}x${viewport.height}@${viewport.scale}`;
}
export function assertScrollGroups(
  images: StageImageResult[],
  expected: TrustedImageExpectation[],
): void {
  const groups = new Map<string, StageImageResult[]>();
  for (const image of images.filter((entry) => entry.kind === "scroll")) {
    const key = `${image.caseId}/${viewportKey(image.viewport)}/${image.state}`;
    const group = groups.get(key) ?? [];
    group.push(image);
    groups.set(key, group);
  }
  const expectedGroups = new Set(
    expected
      .filter((entry) => entry.kind === "scroll")
      .map((entry) => `${entry.caseId}/${viewportKey(entry.viewport)}/${entry.state}`),
  );
  if (groups.size !== expectedGroups.size)
    throw new Error("scroll case/viewport/state coverage is incomplete");
  for (const group of groups.values()) assertOneScrollGroup(group);
}
function assertOneScrollGroup(group: StageImageResult[]): void {
  const sorted = [...group].sort((left, right) => left.actualScrollY - right.actualScrollY);
  let end = 0;
  for (const image of sorted) {
    if (image.actualScrollY > end + 0.01) throw new Error(`scroll coverage gap: ${image.key}`);
    end = Math.max(end, image.actualScrollY + image.viewportHeight);
  }
  const bottom = sorted.at(-1);
  if (!bottom || bottom.actualScrollY < bottom.maxScrollY - 0.01)
    throw new Error("bottom scroll coverage is missing");
}
