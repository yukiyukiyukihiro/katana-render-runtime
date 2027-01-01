import { readFileSync, statSync } from "node:fs";
import path from "node:path";
import {
  checkedReport,
  validateSourceStatistics,
  validateStatistics,
} from "./duplication-check-statistics";
import {
  cloneKey,
  fail,
  pairKey,
  sha256,
  sideFromChunk,
} from "./duplication-check-verified-third-party-javascript";
import type { Duplicate, Exception, ExceptionSide, Policy } from "./duplication-schema";
import { OWNED_SOURCE_FORMATS } from "./owned-source-inventory";
export function validateReport(
  repo: string,
  paths: string[],
  before: Map<string, string>,
  after: Map<string, string>,
  report: unknown,
  policy: Policy,
): number {
  const checked = validateSourceStatistics(paths, before, after, report, policy);
  const hashes = new Map(paths.map((file) => [file, before.get(file) ?? ""]));
  const seen = new Map<string, number>();
  let unresolved = 0;
  for (const duplicate of checked.duplicates) {
    const matched = matchingException(repo, duplicate, hashes, policy.exceptions);
    const key = pairKey(matched.first, matched.second);
    if (matched.approved) seen.set(key, (seen.get(key) ?? 0) + 1);
    else unresolved += 1;
  }
  validateExceptionCoverage(repo, policy.exceptions, hashes, seen);
  return unresolved;
}
export function validateInventoryReport(
  paths: string[],
  report: unknown,
  policy: Policy,
  sourceSnapshot?: { paths: string[]; hashes: Map<string, string>; excludedPaths?: string[] },
): void {
  const checked = checkedReport(report, 1, 1);
  const emptySources =
    sourceSnapshot === undefined ? new Set<string>() : verifiedEmptySources(paths, sourceSnapshot);
  const counts = new Map<string, number>();
  for (const file of paths) {
    const format = OWNED_SOURCE_FORMATS[path.extname(file)];
    if (format === undefined) fail(`unsupported source extension: ${file}`);
    if (!emptySources.has(file)) counts.set(format, (counts.get(format) ?? 0) + 1);
  }
  validateStatistics(
    checked.statistics,
    paths.length - emptySources.size,
    checked.duplicates.length,
    counts,
    policy,
    true,
  );
}
function verifiedEmptySources(
  paths: string[],
  sourceSnapshot: { paths: string[]; hashes: Map<string, string>; excludedPaths?: string[] },
): Set<string> {
  const actualPaths = [...sourceSnapshot.paths].sort();
  const hashPaths = [...sourceSnapshot.hashes.keys()].sort();
  const scannedPaths = [...paths].sort();
  const excludedPaths = [...(sourceSnapshot.excludedPaths ?? [])].sort();
  const accountedPaths = [...scannedPaths, ...excludedPaths].sort();
  if (
    new Set(actualPaths).size !== actualPaths.length ||
    new Set(hashPaths).size !== hashPaths.length ||
    new Set(scannedPaths).size !== scannedPaths.length ||
    new Set(excludedPaths).size !== excludedPaths.length ||
    scannedPaths.some((file) => excludedPaths.includes(file)) ||
    actualPaths.length !== hashPaths.length ||
    actualPaths.some((file, index) => file !== hashPaths[index]) ||
    actualPaths.length !== accountedPaths.length ||
    actualPaths.some((file, index) => file !== accountedPaths[index])
  ) {
    fail("source snapshot paths do not exactly match source hashes");
  }
  const scannedPathSet = new Set(scannedPaths);

  const emptySources = new Set<string>();
  for (const file of actualPaths) {
    const bytes = readFileSync(file);
    const digest = sha256(bytes);
    if (sourceSnapshot.hashes.get(file) !== digest)
      fail(`source changed before duplication probe validation: ${file}`);
    if (scannedPathSet.has(file) && statSync(file).size === 0) {
      if (bytes.length !== 0 || digest !== sha256(new Uint8Array()))
        fail(`invalid empty source identity: ${file}`);
      emptySources.add(file);
    }
  }
  return emptySources;
}
function matchingException(
  repo: string,
  value: Duplicate,
  hashes: Map<string, string>,
  exceptions: Exception[],
): { first: ExceptionSide; second: ExceptionSide; approved: boolean } {
  const first = sideFromChunk(repo, value.firstFile, hashes);
  const second = sideFromChunk(repo, value.secondFile, hashes);
  const key = pairKey(first, second);
  const identity = [sourceIdentity(first), sourceIdentity(second)].sort().join(" | ");
  const matches = exceptions.filter(
    (exception) =>
      pairKey(exception.first, exception.second) === key &&
      exception.fragmentSha256 === sha256(value.fragment) &&
      [sourceIdentity(exception.first), sourceIdentity(exception.second)].sort().join(" | ") ===
        identity,
  );
  if (matches.length > 1) fail("duplicate policy exceptions match the same clone pair");
  return { first, second, approved: matches.length === 1 };
}
function sourceIdentity(side: ExceptionSide): string {
  return `${cloneKey(side)}:${side.sha256}`;
}
function validateExceptionCoverage(
  repo: string,
  exceptions: Exception[],
  hashes: Map<string, string>,
  seen: Map<string, number>,
): void {
  for (const exception of exceptions) {
    const firstFile = path.resolve(repo, exception.first.path);
    const secondFile = path.resolve(repo, exception.second.path);
    if (!hashes.has(firstFile) || !hashes.has(secondFile))
      fail("exception path is outside current source roots");
    if (
      hashes.get(firstFile) !== exception.first.sha256 ||
      hashes.get(secondFile) !== exception.second.sha256
    ) {
      fail("stale exception source SHA");
    }
    if ((seen.get(pairKey(exception.first, exception.second)) ?? 0) !== 1)
      fail("unmatched or ambiguous duplication exception");
  }
}
