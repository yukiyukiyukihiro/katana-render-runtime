import fs from "node:fs";
import path from "node:path";
import type {
  FixtureSourcePin,
  LanguageName,
  ManagedFullCompareRequest,
} from "./managed-full-compare-input";
import {
  assertNativeFramePins,
  createEmptyDirectory,
  type FilePin,
  readJson,
} from "./managed-full-compare-language-acceptance";
import { fileSha256 } from "./mermaid-pair-manifest";
import { verifyNativeFrameEvidence } from "./native-frame-evidence";
export function copyNonemptyFixtures(
  sourceDirectory: string,
  destinationDirectory: string,
  sources: FixtureSourcePin[],
  expectedSlugs: string[],
): void {
  createEmptyDirectory(destinationDirectory);
  const selected = sources.filter((source) => !source.empty);
  if (
    JSON.stringify(selected.map((source) => source.slug).sort()) !== JSON.stringify(expectedSlugs)
  ) {
    throw new Error("Canonical fixture copy selection differs from the pinned nonempty inventory");
  }
  for (const source of selected) {
    const sourcePath = path.join(sourceDirectory, `${source.slug}.md`);
    const destinationPath = path.join(destinationDirectory, `${source.slug}.md`);
    if (source.path !== sourcePath || fileSha256(sourcePath) !== source.markdownSha256) {
      throw new Error(`Canonical fixture changed before raster session creation: ${source.slug}`);
    }
    fs.copyFileSync(sourcePath, destinationPath, fs.constants.COPYFILE_EXCL);
    if (fileSha256(destinationPath) !== source.markdownSha256) {
      throw new Error(`Canonical fixture copy differs from its source pin: ${source.slug}`);
    }
  }
  const copiedNames = fs.readdirSync(destinationDirectory).sort();
  if (
    copiedNames.length !== expectedSlugs.length ||
    copiedNames.some((name, index) => name !== `${expectedSlugs[index]}.md`)
  ) {
    throw new Error("Canonical fixture copy does not contain the exact nonempty inventory");
  }
}
export function loadNativeFrameEvidence(
  request: ManagedFullCompareRequest,
  input: ManagedFullCompareRequest["languages"]["en"],
  language: LanguageName,
  slugs: readonly string[],
): { evidence: ReturnType<typeof verifyNativeFrameEvidence>; pin: FilePin } | undefined {
  if (input.nativeFrameEvidence === undefined) return undefined;
  const evidence = verifyNativeFrameEvidence(
    readJson(input.nativeFrameEvidence.path),
    language,
    slugs,
  );
  if (
    evidence.sourceManifest.path !== request.sourceManifest.path ||
    evidence.sourceManifest.sha256 !== request.sourceManifest.sha256
  ) {
    throw new Error(`${language} native frame evidence has a different source manifest`);
  }
  assertNativeFramePins(evidence, input.nativeFrameCapture);
  return { evidence, pin: filePin(input.nativeFrameEvidence.path) };
}
export function assertWriterResponse(
  response: WriterResponse | BindingResponse,
  expectedPath: string,
  expectedInventory: string[],
  role: "candidate" | "binding",
): void {
  if (response.path !== expectedPath || !/^[a-f0-9]{64}$/.test(response.sha256)) {
    throw new Error(`${role} writer returned an unexpected config path or SHA`);
  }
  if (JSON.stringify(response.inventory) !== JSON.stringify(expectedInventory)) {
    throw new Error(`${role} writer returned a different fixture inventory`);
  }
  if (role === "candidate" && "role" in response && response.role !== "candidate") {
    throw new Error("Candidate session writer returned a different role");
  }
}
export function filePin(filePath: string): FilePin {
  const stat = fs.statSync(filePath);
  return { path: filePath, sha256: fileSha256(filePath), size: stat.size };
}
export interface WriterResponse {
  path: string;
  sha256: string;
  inventory: string[];
  role: "candidate";
}
export interface BindingResponse {
  path: string;
  sha256: string;
  inventory: string[];
}
export function candidateFixtureArgumentPairs(candidateFixtures: string): {
  nativeRender: ["--fixtures-dir", string];
  rasterProcess: ["--fixtures", string];
} {
  return {
    nativeRender: ["--fixtures-dir", candidateFixtures],
    rasterProcess: ["--fixtures", candidateFixtures],
  };
}
