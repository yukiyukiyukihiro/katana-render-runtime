import { lstatSync, mkdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { gunzipSync } from "node:zlib";
import { validateInventoryReport, validateReport } from "./duplication-check-inventory-report";
import { runJscpd } from "./duplication-check-run-jscpd";
import { assertNoUnapprovedClones } from "./duplication-check-unapproved-clones";
import {
  fail,
  filterVerifiedAssets,
  readPolicy,
  sameStrings,
  sha256,
  sourceHashes,
  verifiedThirdPartyJavascript,
} from "./duplication-check-verified-third-party-javascript";
import type { Policy } from "./duplication-schema";
import { collectOwnedSourcePaths } from "./owned-source-inventory";

export { validateInventoryReport, validateReport } from "./duplication-check-inventory-report";
export { runJscpd, storeJscpdReport } from "./duplication-check-run-jscpd";
export {
  assertNoUnapprovedClones,
  assertToolSucceeded,
} from "./duplication-check-unapproved-clones";
export {
  sha256,
  verifiedThirdPartyJavascript,
} from "./duplication-check-verified-third-party-javascript";

function main(): void {
  const repo = path.resolve(import.meta.dir, "../..");
  const policy = readPolicy(path.join(import.meta.dir, "duplication-policy.json"));
  const allPaths = collectOwnedSourcePaths(repo, policy);
  const excludedAssets = verifiedThirdPartyJavascript(
    repo,
    allPaths,
    policy.assetManifest,
    policy.assetResourcesRoot,
    policy.assetSourceKinds,
  );
  const paths = filterVerifiedAssets(allPaths, excludedAssets);
  const before = sourceHashes(allPaths);
  for (const [file, expectedSha] of excludedAssets) {
    if (before.get(file) !== expectedSha) fail("Draw.io asset changed after manifest verification");
  }
  const output = path.join(repo, "tmp/quality/duplication");
  mkdirSync(output, { recursive: true });
  runAndValidateInventoryProbe(repo, output, policy, excludedAssets, paths, {
    paths: allPaths,
    hashes: before,
    excludedPaths: [...excludedAssets.keys()],
  });
  assertCurrentSourceSet(repo, policy, allPaths, excludedAssets);
  const afterInventory = sourceHashes(allPaths);
  assertStableSources(allPaths, before, afterInventory);
  const finalReportPath = runJscpd(
    repo,
    output,
    policy,
    excludedAssets,
    policy.minLines,
    policy.minTokens,
    "final",
  );
  const report: unknown = readCurrentReport(finalReportPath);
  assertCurrentSourceSet(repo, policy, allPaths, excludedAssets);
  const after = sourceHashes(allPaths);
  assertStableSources(allPaths, before, after);
  const unresolved = validateReport(repo, paths, before, after, report, policy);
  assertNoUnapprovedClones(unresolved);
  console.log(
    `duplication gate passed: ${paths.length} sources, ${unresolved} unapproved clone pairs`,
  );
}
function assertCurrentSourceSet(
  repo: string,
  policy: Policy,
  expectedPaths: string[],
  expectedAssets: Map<string, string>,
): void {
  const currentPaths = collectOwnedSourcePaths(repo, policy);
  if (!sameStrings(currentPaths, expectedPaths)) fail("source set changed during duplication scan");
  const currentAssets = verifiedThirdPartyJavascript(
    repo,
    currentPaths,
    policy.assetManifest,
    policy.assetResourcesRoot,
    policy.assetSourceKinds,
  );
  if (
    currentAssets.size !== expectedAssets.size ||
    [...currentAssets].some(([file, digest]) => expectedAssets.get(file) !== digest)
  ) {
    fail("Draw.io asset manifest boundary changed during duplication scan");
  }
}
function assertStableSources(
  paths: string[],
  before: Map<string, string>,
  after: Map<string, string>,
): void {
  for (const file of paths) {
    if (before.get(file) !== after.get(file))
      fail(`source changed during duplication scan: ${file}`);
  }
}
export function readCurrentReport(reportPath: string): unknown {
  if (!lstatSync(reportPath).isFile()) fail("jscpd did not produce report.json");
  const bytes = readFileSync(reportPath);
  const compressed = reportPath.endsWith(".json.gz");
  if (compressed) {
    const filenameDigest = path.basename(reportPath).match(/^([a-f0-9]{64})\.json\.gz$/)?.[1];
    if (filenameDigest === undefined || sha256(bytes) !== filenameDigest) {
      fail("content-addressed compressed report hash mismatch");
    }
  }
  const reportBytes = compressed ? gunzipSync(bytes) : bytes;
  return JSON.parse(reportBytes.toString("utf8"));
}
export function runAndValidateInventoryProbe(
  repo: string,
  output: string,
  policy: Policy,
  excludedAssets: Map<string, string>,
  paths: string[],
  sourceSnapshot?: { paths: string[]; hashes: Map<string, string>; excludedPaths?: string[] },
): string {
  const reportPath = runJscpd(repo, output, policy, excludedAssets, 1, 1, "probe");
  validateInventoryReport(paths, readCurrentReport(reportPath), policy, sourceSnapshot);
  return reportPath;
}
type CliArguments = { kind: "run" } | { kind: "help" } | { kind: "invalid"; arguments: string[] };
export function resolveCliArguments(args: readonly string[]): CliArguments {
  if (args.length === 0) return { kind: "run" };
  if (args.length === 1 && args[0] === "--help") return { kind: "help" };
  return { kind: "invalid", arguments: [...args] };
}
const usage = "Usage: bun scripts/quality/duplication-check.ts [--help]";
if (import.meta.main) {
  const cli = resolveCliArguments(process.argv.slice(2));
  if (cli.kind === "help") {
    console.log(usage);
  } else if (cli.kind === "invalid") {
    console.error(`Unknown or unsupported arguments: ${cli.arguments.join(" ")}\n${usage}`);
    process.exitCode = 2;
  } else {
    try {
      main();
    } catch (error) {
      console.error(error instanceof Error ? error.message : String(error));
      process.exitCode = 1;
    }
  }
}
