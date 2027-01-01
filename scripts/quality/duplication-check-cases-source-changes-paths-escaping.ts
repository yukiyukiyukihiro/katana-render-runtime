import { expect, test } from "bun:test";
import { assertToolSucceeded, sha256, validateReport } from "./duplication-check";
import { report } from "./duplication-check-fixture-cli";
import { firstPath, repo, sourceState } from "./duplication-check-fixture-source-state";
export function registerSourceChangesPathsEscaping(): void {
  test("rejects source changes and paths escaping the repository", () => {
    const changed = sourceState();
    changed.after.set(firstPath, sha256("changed source"));
    expect(() =>
      validateReport(repo, changed.paths, changed.before, changed.after, report(), changed.policy),
    ).toThrow("changed during");

    const escaped = sourceState();
    expect(() =>
      validateReport(
        repo,
        escaped.paths,
        escaped.before,
        escaped.after,
        report(1, "/outside/escape.rs"),
        escaped.policy,
      ),
    ).toThrow("escapes repository");
  });
  test("rejects incomplete statistics and failed engine status", () => {
    const state = sourceState();
    const incomplete = report();
    incomplete.statistics.total.sources = 1;
    expect(() =>
      validateReport(repo, state.paths, state.before, state.after, incomplete, state.policy),
    ).toThrow("source count");
    expect(() => assertToolSucceeded(1)).toThrow("status 1");
    expect(() => assertToolSucceeded(null)).toThrow("status null");
    expect(() => assertToolSucceeded(0)).not.toThrow();
  });
  test("rejects malformed chunk locations and non-integer statistics", () => {
    const state = sourceState();
    const malformed = report(1);
    const duplicate = malformed.duplicates[0];
    if (duplicate === undefined) throw new Error("fixture duplicate is missing");
    duplicate.firstFile.startLoc.line = -1;
    expect(() =>
      validateReport(repo, state.paths, state.before, state.after, malformed, state.policy),
    ).toThrow("duplicate record");

    const invalidCounts = report();
    invalidCounts.statistics.total.sources = -1;
    expect(() =>
      validateReport(repo, state.paths, state.before, state.after, invalidCounts, state.policy),
    ).toThrow("source count");
  });
}
