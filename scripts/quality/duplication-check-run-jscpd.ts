import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import {
  lstatSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  renameSync,
  rmSync,
  unlinkSync,
  writeFileSync,
} from "node:fs";
import os from "node:os";
import path from "node:path";
import { gunzipSync, gzipSync, constants as zlibConstants } from "node:zlib";
import {
  assertToolSucceeded,
  canonicalConfigFile,
  ignorePatterns,
} from "./duplication-check-unapproved-clones";
import { fail, isRecord, sha256 } from "./duplication-check-verified-third-party-javascript";
import type { Policy } from "./duplication-schema";
export function runJscpd(
  repo: string,
  output: string,
  policy: Policy,
  excludedAssets: Map<string, string>,
  minLines: number,
  minTokens: number,
  role: "probe" | "final" | "latest" = "latest",
): string {
  mkdirSync(output, { recursive: true });
  let engineOutput: string | undefined;
  let config: { directory: string; file: string } | undefined;
  try {
    engineOutput = mkdtempSync(path.join(os.tmpdir(), "krr-jscpd-output-"));
    config = canonicalConfigFile(policy);
    const args = [
      "--from",
      "jscpd==5.4.1",
      "jscpd",
      "--config",
      config.file,
      "--absolute",
      "--format",
      policy.formats.join(","),
      "--mode",
      policy.mode,
      "--min-lines",
      String(minLines),
      "--min-tokens",
      String(minTokens),
      "--threshold",
      "100",
      "--reporters",
      "json",
      "--report-name",
      "report",
      "--output",
      engineOutput,
      "--ignore",
      ignorePatterns(repo, policy, excludedAssets),
      ...policy.roots.map((root) => path.join(repo, root)),
    ];
    try {
      execFileSync("uvx", args, { cwd: repo, stdio: "inherit" });
    } catch (error) {
      assertToolSucceeded(
        isRecord(error) && typeof error.status === "number" ? error.status : null,
      );
    }
    const reportPath = path.join(engineOutput, "report.json");
    if (!lstatSync(reportPath).isFile()) fail("jscpd did not produce report.json");
    const digest = storeJscpdReport(output, readFileSync(reportPath), role);
    return path.join(output, "reports", `${digest}.json.gz`);
  } finally {
    if (config !== undefined) rmSync(config.directory, { recursive: true, force: true });
    if (engineOutput !== undefined) rmSync(engineOutput, { recursive: true, force: true });
  }
}
export function storeJscpdReport(
  output: string,
  report: Uint8Array,
  role: "probe" | "final" | "latest",
): string {
  mkdirSync(output, { recursive: true });
  const contentSha256 = sha256(report);
  const compressed = gzipSync(report, { level: zlibConstants.Z_BEST_SPEED });
  const digest = sha256(compressed);
  const reportsDirectory = path.join(output, "reports");
  mkdirSync(reportsDirectory, { recursive: true });
  const archivedReport = path.join(reportsDirectory, `${digest}.json.gz`);
  if (lstatMaybeFile(archivedReport)) {
    const previous = readFileSync(archivedReport);
    let previousReport: Buffer;
    try {
      previousReport = gunzipSync(previous);
    } catch {
      fail(`content-addressed compressed report is invalid: ${archivedReport}`);
    }
    if (
      sha256(previous) !== digest ||
      !previous.equals(compressed) ||
      sha256(previousReport) !== contentSha256
    ) {
      fail(`content-addressed compressed report hash mismatch: ${archivedReport}`);
    }
  } else {
    writeAtomically(archivedReport, compressed);
  }
  const roleRecord = Buffer.from(
    `${JSON.stringify(
      {
        role,
        sha256: digest,
        contentSha256,
        encoding: "gzip",
        report: `reports/${digest}.json.gz`,
      },
      null,
      2,
    )}\n`,
  );
  writeAtomically(path.join(reportsDirectory, `${role}-latest.json`), roleRecord);
  if (role === "final" || role === "latest")
    writeAtomically(path.join(output, "report.json"), report);
  return digest;
}
function lstatMaybeFile(file: string): boolean {
  try {
    return lstatSync(file).isFile();
  } catch (error) {
    if (isRecord(error) && error.code === "ENOENT") return false;
    throw error;
  }
}
function writeAtomically(destination: string, data: Uint8Array): void {
  const temporary = path.join(
    path.dirname(destination),
    `.${path.basename(destination)}.${process.pid}.${randomUUID()}.tmp`,
  );
  try {
    writeFileSync(temporary, data, { flag: "wx" });
    renameSync(temporary, destination);
  } catch (error) {
    try {
      unlinkSync(temporary);
    } catch (cleanupError) {
      if (!isRecord(cleanupError) || cleanupError.code !== "ENOENT") throw cleanupError;
    }
    throw error;
  }
}
