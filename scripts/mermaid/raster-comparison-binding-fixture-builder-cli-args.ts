import { physicalFileIdentity } from "./raster-comparison-binding";
import type { comparisonBuilderFixture } from "./raster-comparison-binding-fixture-builder";
export function comparisonBuilderCliArgs(
  input: ReturnType<typeof comparisonBuilderFixture>["input"],
): string[] {
  return [
    "--trusted-repository-root",
    input.trustedRepositoryRoot,
    "--fixtures",
    input.fixturesDir,
    "--config",
    input.configPath,
    "--official-receipt",
    input.official.receiptPath,
    "--official-receipt-sha256",
    input.official.receiptSha256,
    "--official-process-evidence",
    input.official.processEvidencePath,
    "--official-process-sha256",
    input.official.processEvidenceSha256,
    "--official-pair-directory",
    input.official.pairDirectory,
    "--candidate-receipt",
    input.candidate.receiptPath,
    "--candidate-receipt-sha256",
    input.candidate.receiptSha256,
    "--candidate-process-evidence",
    input.candidate.processEvidencePath,
    "--candidate-process-sha256",
    input.candidate.processEvidenceSha256,
    "--candidate-pair-directory",
    input.candidate.pairDirectory,
  ];
}
export function physicalReadDiagnostic(filePath: string): Record<string, unknown> {
  try {
    physicalFileIdentity(filePath);
  } catch (error) {
    if (!(error instanceof Error)) throw error;
    const prefix = `Raster comparison input changed while reading: ${filePath} `;
    if (!error.message.startsWith(prefix)) throw error;
    return JSON.parse(error.message.slice(prefix.length)) as Record<string, unknown>;
  }
  throw new Error("expected physical read rejection");
}
