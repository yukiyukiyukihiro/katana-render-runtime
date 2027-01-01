import path from "node:path";
import { fail } from "./duplication-check-verified-third-party-javascript";
import { type Policy, type Report, reportSchema } from "./duplication-schema";
import { OWNED_SOURCE_FORMATS } from "./owned-source-inventory";
export function checkedReport(value: unknown, minLines: number, minTokens: number): Report {
  const parsed = reportSchema.safeParse(value);
  if (!parsed.success) {
    const label = parsed.error.issues.some((issue) => issue.path[0] === "duplicates")
      ? "invalid jscpd duplicate record"
      : "invalid jscpd JSON report";
    fail(`${label}: ${parsed.error.message}`);
  }
  for (const duplicate of parsed.data.duplicates) {
    if (duplicate.lines < minLines || duplicate.tokens < minTokens)
      fail("invalid jscpd duplicate record");
  }
  return parsed.data;
}
export function validateSourceStatistics(
  paths: string[],
  before: Map<string, string>,
  after: Map<string, string>,
  report: unknown,
  policy: Policy,
): Report {
  const checked = checkedReport(report, policy.minLines, policy.minTokens);
  const expectedByFormat = countAndVerifySources(paths, before, after);
  validateStatistics(
    checked.statistics,
    paths.length,
    checked.duplicates.length,
    expectedByFormat,
    policy,
    false,
  );
  return checked;
}
function countAndVerifySources(
  paths: string[],
  before: Map<string, string>,
  after: Map<string, string>,
): Map<string, number> {
  const expectedByFormat = new Map<string, number>();
  for (const file of paths) {
    const format = OWNED_SOURCE_FORMATS[path.extname(file)];
    if (format === undefined) fail(`unsupported source extension: ${file}`);
    expectedByFormat.set(format, (expectedByFormat.get(format) ?? 0) + 1);
    if (before.get(file) !== after.get(file))
      fail(`source changed during duplication scan: ${file}`);
  }
  return expectedByFormat;
}
export function validateStatistics(
  stats: Report["statistics"],
  expectedSources: number,
  expectedClones: number,
  expectedByFormat: Map<string, number>,
  policy: Policy,
  exactSourceCount: boolean,
): void {
  if (
    exactSourceCount
      ? stats.total.sources !== expectedSources
      : stats.total.sources > expectedSources
  )
    fail("jscpd source count does not match scanned roots");
  if (stats.total.clones !== expectedClones)
    fail("jscpd clone count does not match duplicate records");
  let formatSourceTotal = 0;
  let formatCloneTotal = 0;
  for (const format of policy.formats) {
    const counts = stats.formats[format];
    const expected = expectedByFormat.get(format) ?? 0;
    if (exactSourceCount ? counts.sources !== expected : counts.sources > expected)
      fail(`jscpd ${format} source count does not match scanned roots`);
    formatSourceTotal += counts.sources;
    formatCloneTotal += counts.clones;
  }
  if (formatSourceTotal !== stats.total.sources)
    fail("jscpd total and per-format source counts disagree");
  if (formatCloneTotal !== stats.total.clones)
    fail("jscpd total and per-format clone counts disagree");
}
