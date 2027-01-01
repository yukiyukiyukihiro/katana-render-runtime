import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { fail, sameStrings } from "./duplication-check-verified-third-party-javascript";
import type { Policy } from "./duplication-schema";
export function assertToolSucceeded(status: number | null): void {
  if (status !== 0) fail(`jscpd execution failed with status ${String(status)}`);
}
export function assertNoUnapprovedClones(count: number): void {
  if (!Number.isInteger(count) || count < 0) fail("invalid unapproved clone count");
  if (count > 0) fail(`duplication gate found ${count} unapproved clone pair(s)`);
}
export function canonicalConfigFile(policy: Policy): { directory: string; file: string } {
  const directory = mkdtempSync(path.join(os.tmpdir(), "krr-jscpd-config-"));
  const file = path.join(directory, "jscpd.json");
  try {
    writeFileSync(file, JSON.stringify({ skipLocal: false, skipIsolated: [] }, null, 2), {
      flag: "wx",
    });
    if (policy.engine !== "jscpd@5.4.1") fail("unsupported jscpd engine pin");
    return { directory, file };
  } catch (error) {
    rmSync(directory, { recursive: true, force: true });
    throw error;
  }
}
export function ignorePatterns(
  repo: string,
  policy: Policy,
  excludedAssets: Map<string, string>,
): string {
  const patterns = ["**/generated/**", "**/vendor/**", "**/target/**", "**/node_modules/**"];
  for (const file of excludedAssets.keys()) {
    const relative = path.relative(repo, file).split(path.sep).join("/");
    if (/[,*?{}[\]]/.test(relative))
      fail(`unsupported glob character in manifest resource path: ${relative}`);
    patterns.push(`**/${relative}`);
  }
  if (!sameStrings(policy.excludes, ["generated", "vendor", "target", "node_modules"])) {
    fail("source exclusion policy changed unexpectedly");
  }
  return patterns.join(",");
}
