import fs from "node:fs";
import path from "node:path";
import {
  type ManagedFullCompareRequest,
  type PinnedInputs,
  validateLanguageInventory,
} from "./managed-full-compare-input";
import type { LanguageAcceptance, ManagedStep } from "./managed-full-compare-language";
import type { runManagedCommand } from "./managed-full-compare-process";
import type { FullScoreFailure } from "./managed-full-compare-results";
import { fileSha256, sha256 } from "./mermaid-pair-manifest";
import { physicalFileIdentity, RasterComparisonBinding } from "./raster-comparison-binding";
import type { RasterFileIdentity } from "./raster-production-binding";
export interface BuildResponse {
  receipt: string;
}
export type LanguageResult = LanguageAcceptance | FullScoreFailure;
export interface RunReceipt {
  schema: "krr-mermaid-managed-full-run-v1";
  status: "completed" | "failed";
  diagnosticOnly: false;
  accepted: boolean;
  request: { path: string; sha256: string };
  receiptPath: string;
  source: { path: string; sha256: string; digest: string; fileCount: number } | null;
  buildReceipt: { path: string; sha256: string } | null;
  languages: LanguageResult[];
  steps: ManagedStep[];
  acceptance: { R01: boolean; R02: boolean };
  error: string | null;
}
export function validateOfficialBaselines(
  request: ManagedFullCompareRequest,
  pins: PinnedInputs,
): void {
  for (const language of ["en", "ja"] as const) {
    const input = request.languages[language];
    const inventory = validateLanguageInventory(request, language, pins.fixtureSources[language]);
    RasterComparisonBinding.validateOfficialRole(
      request.repositoryRoot,
      {
        receiptPath: input.officialReceipt.path,
        receiptSha256: input.officialReceipt.sha256,
        processEvidencePath: input.officialProcessEvidence.path,
        processEvidenceSha256: input.officialProcessEvidence.sha256,
        pairDirectory: input.officialPairDirectory,
      },
      inventory.slugs,
    );
  }
}
export function readPinnedRequest(
  requestPath: string,
  expectedSha256: string,
): { bytes: Buffer; identity: RasterFileIdentity } {
  const canonical = path.resolve(requestPath);
  const stat = fs.lstatSync(requestPath);
  const bytes = fs.readFileSync(requestPath);
  if (
    !path.isAbsolute(requestPath) ||
    canonical !== requestPath ||
    stat.isSymbolicLink() ||
    !stat.isFile() ||
    fs.realpathSync(requestPath) !== requestPath ||
    !/^[a-f0-9]{64}$/.test(expectedSha256) ||
    sha256(bytes) !== expectedSha256 ||
    fileSha256(requestPath) !== expectedSha256
  ) {
    throw new Error("Run request must be an externally pinned canonical regular file");
  }
  const identity = physicalFileIdentity(requestPath);
  if (identity.sha256 !== expectedSha256) {
    throw new Error("Run request changed while it was being read");
  }
  return { bytes, identity };
}
export function createRunRoot(outputRoot: string): void {
  fs.mkdirSync(outputRoot, { mode: 0o700 });
  fs.mkdirSync(path.join(outputRoot, "logs"), { mode: 0o700 });
}
export function initialReceipt(
  requestPath: string,
  requestSha256: string,
  steps: ManagedStep[],
  languages: LanguageResult[],
  request: ManagedFullCompareRequest,
  sourceDigest: string,
  fileCount: number,
): RunReceipt {
  return {
    schema: "krr-mermaid-managed-full-run-v1",
    status: "failed",
    diagnosticOnly: false,
    accepted: false,
    request: { path: requestPath, sha256: requestSha256 },
    receiptPath: path.join(request.outputRoot, "receipt.json"),
    source: {
      path: request.sourceManifest.path,
      sha256: request.sourceManifest.sha256,
      digest: sourceDigest,
      fileCount,
    },
    buildReceipt: null,
    languages,
    steps,
    acceptance: { R01: false, R02: false },
    error: null,
  };
}
export function stepRecord(result: ReturnType<typeof runManagedCommand>): ManagedStep {
  return {
    label: result.label,
    argv: result.argv,
    cwd: result.cwd,
    stdoutPath: result.stdoutPath,
    stderrPath: result.stderrPath,
    exitPath: result.exitPath,
    actualExitCode: result.exitCode,
    signal: result.signal,
    spawnError: result.spawnError,
  };
}
