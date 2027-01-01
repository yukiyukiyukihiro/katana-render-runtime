import path from "node:path";
import type { ManagedFullCompareRequest } from "./managed-full-compare-input";
import type { LanguageAcceptance, ManagedStep } from "./managed-full-compare-language";
import {
  parseChildJson,
  requireCommandSuccess,
  runManagedCommand,
} from "./managed-full-compare-process";
import type { FullScoreFailure } from "./managed-full-compare-results";
import {
  type BuildResponse,
  type LanguageResult,
  stepRecord,
} from "./managed-full-compare-run-receipt";
import {
  type parseSourceManifest,
  sameFileRecords,
  verifyNativeBuildReceipt,
} from "./native-build-receipt";
export function buildNativeCli(
  request: ManagedFullCompareRequest,
  sourceDigest: string,
  sourceFiles: ReturnType<typeof parseSourceManifest>["files"],
  steps: ManagedStep[],
): { receiptPath: string; binaryPath: string } {
  const argv = [
    request.tools.python.path,
    "scripts/mermaid/produce_native_cli_build_receipt.py",
    "--root",
    request.repositoryRoot,
    "--expected-source",
    request.sourceManifest.path,
    "--expected-source-sha256",
    request.sourceManifest.sha256,
    "--protected-registry",
    request.protectedRegistry.path,
    "--protected-registry-sha256",
    request.protectedRegistry.sha256,
    "--cargo",
    request.tools.cargo.path,
    "--rustc",
    request.tools.rustc.path,
    "--runtime",
    request.runtime.path,
  ];
  const result = runManagedCommand(
    request.outputRoot,
    "native-cli-build",
    argv,
    request.repositoryRoot,
    { kind: "python3", ...request.tools.python },
  );
  steps.push(stepRecord(result));
  requireCommandSuccess(result);
  const response = parseChildJson<BuildResponse>(result, "managed native build producer");
  const summary = verifyNativeBuildReceipt(
    response.receipt,
    path.join(path.dirname(response.receipt), "frozen/krr"),
    request.runtime.path,
    request.repositoryRoot,
  );
  assertCallerSourceBinding(summary, sourceDigest, sourceFiles);
  return { receiptPath: response.receipt, binaryPath: summary.binaryPath };
}
export function assertCallerSourceBinding(
  summary: Pick<
    ReturnType<typeof verifyNativeBuildReceipt>,
    "sourceManifestSha256" | "sourceDigest" | "sourceFiles"
  >,
  sourceDigest: string,
  sourceFiles: ReturnType<typeof parseSourceManifest>["files"],
): void {
  if (summary.sourceDigest !== sourceDigest || !sameFileRecords(summary.sourceFiles, sourceFiles)) {
    throw new Error("Managed native build receipt does not bind the caller-pinned source");
  }
}
export async function runLanguageComparisons(
  runLanguage: (language: "en" | "ja") => Promise<LanguageAcceptance>,
  verifyAfterFailure: () => void,
  onResult?: (result: LanguageResult) => void,
): Promise<LanguageResult[]> {
  const results: LanguageResult[] = [];
  for (const language of ["en", "ja"] as const) {
    try {
      const result = await runLanguage(language);
      results.push(result);
      onResult?.(result);
    } catch (error) {
      const result: FullScoreFailure = {
        kind: "failure",
        language,
        error: error instanceof Error ? error.message : String(error),
        accepted: false,
      };
      results.push(result);
      onResult?.(result);
      verifyAfterFailure();
    }
  }
  return results;
}
