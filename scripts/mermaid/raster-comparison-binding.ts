import { parseArgs } from "node:util";
import { writeRasterComparisonConfig } from "./raster-comparison-binding-config";

export { writeRasterComparisonConfig } from "./raster-comparison-binding-config";
export { physicalFileIdentity } from "./raster-comparison-binding-physical-file-identity";
export { RasterComparisonBinding } from "./raster-comparison-binding-raster-comparison-binding-private-repository";
export type { RasterRoleConfigInput } from "./raster-comparison-binding-role-config-input";

function requiredCliValue(
  values: Record<string, string | boolean | undefined>,
  name: string,
): string {
  const value = values[name];
  if (typeof value !== "string" || value.length === 0)
    throw new Error(`Missing required --${name}`);
  return value;
}
export function parseRasterComparisonConfigCli(args: string[]) {
  const { values } = parseArgs({
    args,
    options: {
      "trusted-repository-root": { type: "string" },
      fixtures: { type: "string" },
      config: { type: "string" },
      "official-receipt": { type: "string" },
      "official-receipt-sha256": { type: "string" },
      "official-process-evidence": { type: "string" },
      "official-process-sha256": { type: "string" },
      "official-pair-directory": { type: "string" },
      "candidate-receipt": { type: "string" },
      "candidate-receipt-sha256": { type: "string" },
      "candidate-process-evidence": { type: "string" },
      "candidate-process-sha256": { type: "string" },
      "candidate-pair-directory": { type: "string" },
    },
    strict: true,
    allowPositionals: false,
  });
  const value = (name: string) => requiredCliValue(values, name);
  return writeRasterComparisonConfig({
    trustedRepositoryRoot: value("trusted-repository-root"),
    fixturesDir: value("fixtures"),
    configPath: value("config"),
    official: {
      receiptPath: value("official-receipt"),
      receiptSha256: value("official-receipt-sha256"),
      processEvidencePath: value("official-process-evidence"),
      processEvidenceSha256: value("official-process-sha256"),
      pairDirectory: value("official-pair-directory"),
    },
    candidate: {
      receiptPath: value("candidate-receipt"),
      receiptSha256: value("candidate-receipt-sha256"),
      processEvidencePath: value("candidate-process-evidence"),
      processEvidenceSha256: value("candidate-process-sha256"),
      pairDirectory: value("candidate-pair-directory"),
    },
  });
}
if (import.meta.main) {
  try {
    const result = parseRasterComparisonConfigCli(process.argv.slice(2));
    process.stdout.write(`${JSON.stringify(result)}\n`);
  } catch (error) {
    const detail = error instanceof Error ? error.message : String(error);
    process.stderr.write(`${detail}\n`);
    process.exitCode = 1;
  }
}
