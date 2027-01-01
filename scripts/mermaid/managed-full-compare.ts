import path from "node:path";
import { parseArgs } from "node:util";
import {
  type ManagedFullCompareRequest,
  type PinnedInputs,
  parseManagedFullCompareRequest,
  validateFreshInputState,
  validatePinnedInputs,
} from "./managed-full-compare-input";
import { type ManagedStep, runManagedLanguage } from "./managed-full-compare-language";
import { writeExclusive } from "./managed-full-compare-process";
import { requireFullScoreAcceptance } from "./managed-full-compare-results";
import {
  assertCallerSourceBinding,
  buildNativeCli,
  runLanguageComparisons,
} from "./managed-full-compare-run-language-comparisons";
import {
  createRunRoot,
  initialReceipt,
  type LanguageResult,
  type RunReceipt,
  readPinnedRequest,
  validateOfficialBaselines,
} from "./managed-full-compare-run-receipt";
import { fileSha256 } from "./mermaid-pair-manifest";
import {
  parseSourceManifest,
  sameFileRecords,
  verifyNativeBuildReceipt,
} from "./native-build-receipt";
import { captureNativeSourceManifest } from "./native-source-manifest";
import { physicalFileIdentity } from "./raster-comparison-binding";
import { type RasterFileIdentity, sameRasterFileIdentity } from "./raster-production-binding";

export {
  assertCallerSourceBinding,
  runLanguageComparisons,
} from "./managed-full-compare-run-language-comparisons";
export type { LanguageResult, RunReceipt } from "./managed-full-compare-run-receipt";
export async function runManagedFullComparison(
  requestPath: string,
  requestSha256: string,
): Promise<RunReceipt> {
  const requestFile = readPinnedRequest(requestPath, requestSha256);
  const request = parseManagedFullCompareRequest(
    JSON.parse(requestFile.bytes.toString("utf8")) as unknown,
  );
  const pins = validatePinnedInputs(request);
  const expectedSource = parseSourceManifest(request.sourceManifest.path);
  const sourceBefore = captureNativeSourceManifest(request.repositoryRoot);
  if (!sameFileRecords(expectedSource.files, sourceBefore.files)) {
    throw new Error("Current managed source differs from the caller-pinned source manifest");
  }
  createRunRoot(request.outputRoot);
  const steps: ManagedStep[] = [];
  const languages: LanguageResult[] = [];
  const receipt = initialReceipt(
    requestPath,
    requestSha256,
    steps,
    languages,
    request,
    expectedSource.digest,
    expectedSource.files.length,
  );
  try {
    validateOfficialBaselines(request, pins);
    const build = buildNativeCli(request, expectedSource.digest, expectedSource.files, steps);
    const buildReceiptPath = build.receiptPath;
    receipt.buildReceipt = { path: buildReceiptPath, sha256: fileSha256(buildReceiptPath) };
    await runLanguageComparisons(
      async (language) =>
        runManagedLanguage(
          request,
          language,
          buildReceiptPath,
          build.binaryPath,
          request.outputRoot,
          steps,
          pins.fixtureSources[language],
        ),
      () =>
        verifyFinalState(
          request,
          pins,
          requestPath,
          requestSha256,
          requestFile.identity,
          expectedSource.digest,
          expectedSource.files,
          buildReceiptPath,
          build.binaryPath,
        ),
      (result) => languages.push(result),
    );
    verifyFinalState(
      request,
      pins,
      requestPath,
      requestSha256,
      requestFile.identity,
      expectedSource.digest,
      expectedSource.files,
      buildReceiptPath,
      build.binaryPath,
    );
    requireFullScoreAcceptance(languages);
    receipt.status = "completed";
    receipt.accepted = true;
    receipt.acceptance = { R01: true, R02: true };
  } catch (error) {
    receipt.status = "failed";
    receipt.error = error instanceof Error ? error.message : String(error);
  }
  writeExclusive(path.join(request.outputRoot, "receipt.json"), receipt);
  return receipt;
}
function verifyFinalState(
  request: ManagedFullCompareRequest,
  pins: PinnedInputs,
  requestPath: string,
  requestSha256: string,
  requestIdentity: RasterFileIdentity,
  sourceDigest: string,
  sourceFiles: ReturnType<typeof parseSourceManifest>["files"],
  buildReceiptPath: string,
  binaryPath: string,
): void {
  validateFreshInputState(request, pins);
  if (
    fileSha256(requestPath) !== requestSha256 ||
    !sameRasterFileIdentity(requestIdentity, physicalFileIdentity(requestPath))
  )
    throw new Error("Run request changed during execution");
  const currentSource = captureNativeSourceManifest(request.repositoryRoot);
  const build = verifyNativeBuildReceipt(
    buildReceiptPath,
    binaryPath,
    request.runtime.path,
    request.repositoryRoot,
  );
  assertCallerSourceBinding(build, sourceDigest, sourceFiles);
  if (
    !sameFileRecords(sourceFiles, currentSource.files) ||
    build.sourceDigest !== currentSource.digest
  ) {
    throw new Error("Current source or managed build receipt changed during comparison");
  }
}
function parseCli(argv: string[]): { request: string; requestSha256: string } {
  const { values } = parseArgs({
    args: argv,
    options: { request: { type: "string" }, "request-sha256": { type: "string" } },
    strict: true,
    allowPositionals: false,
  });
  if (typeof values.request !== "string" || typeof values["request-sha256"] !== "string") {
    throw new Error("Usage: managed-full-compare.ts --request PATH --request-sha256 SHA");
  }
  return { request: values.request, requestSha256: values["request-sha256"] };
}
if (import.meta.main) {
  try {
    const args = parseCli(process.argv.slice(2));
    const receipt = await runManagedFullComparison(args.request, args.requestSha256);
    process.stdout.write(
      `${JSON.stringify({
        accepted: receipt.accepted,
        receipt: receipt.receiptPath,
      })}\n`,
    );
    if (!receipt.accepted) process.exitCode = 1;
  } catch (error) {
    process.stderr.write(`${error instanceof Error ? error.message : String(error)}\n`);
    process.exitCode = 1;
  }
}
