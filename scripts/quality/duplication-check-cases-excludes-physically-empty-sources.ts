import { expect, test } from "bun:test";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import {
  assertNoUnapprovedClones,
  sha256,
  validateInventoryReport,
  validateReport,
} from "./duplication-check";
import { report } from "./duplication-check-fixture-cli";
import { exactException } from "./duplication-check-fixture-manifest";
import { repo, sourceState } from "./duplication-check-fixture-source-state";
export function registerExcludesPhysicallyEmptySources(): void {
  test("excludes only physically empty sources with an exact unchanged source snapshot", () => {
    const fixture = mkdtempSync(path.join(os.tmpdir(), "krr-dup-empty-source-"));
    const empty = path.join(fixture, "empty.js");
    const rust = path.join(fixture, "source.rs");
    const whitespace = path.join(fixture, "whitespace.ts");
    const commentOnly = path.join(fixture, "comment-only.js");
    const unsupported = path.join(fixture, "unsupported.txt");
    try {
      writeFileSync(empty, "");
      writeFileSync(rust, "fn current_source() {}\n");
      const paths = [empty, rust];
      const hashes = new Map(paths.map((file) => [file, sha256(readFileSync(file))]));
      const probe = report();
      probe.statistics.total.sources = 1;
      probe.statistics.formats.rust.sources = 1;
      probe.statistics.formats.python.sources = 0;
      expect(() => validateInventoryReport(paths, probe, sourceState().policy)).toThrow(
        "source count",
      );
      expect(() =>
        validateInventoryReport(paths, probe, sourceState().policy, { paths, hashes }),
      ).not.toThrow();

      const staleHashes = new Map(hashes);
      staleHashes.set(empty, sha256("was not empty"));
      expect(() =>
        validateInventoryReport(paths, probe, sourceState().policy, {
          paths,
          hashes: staleHashes,
        }),
      ).toThrow("source changed");
      expect(() =>
        validateInventoryReport(paths, probe, sourceState().policy, {
          paths: [...paths, path.join(fixture, "omitted.rs")],
          hashes,
        }),
      ).toThrow("exactly match");

      writeFileSync(whitespace, " \n");
      writeFileSync(commentOnly, "// retained source\n");
      const nonemptyPaths = [...paths, whitespace, commentOnly];
      const nonemptyHashes = new Map(
        nonemptyPaths.map((file) => [file, sha256(readFileSync(file))]),
      );
      expect(() =>
        validateInventoryReport(nonemptyPaths, probe, sourceState().policy, {
          paths: nonemptyPaths,
          hashes: nonemptyHashes,
        }),
      ).toThrow("source count");

      writeFileSync(unsupported, "source");
      const unsupportedHashes = new Map([[unsupported, sha256(readFileSync(unsupported))]]);
      expect(() =>
        validateInventoryReport([unsupported], probe, sourceState().policy, {
          paths: [unsupported],
          hashes: unsupportedHashes,
        }),
      ).toThrow("unsupported source extension");

      writeFileSync(empty, "became nonempty");
      expect(() =>
        validateInventoryReport(paths, probe, sourceState().policy, { paths, hashes }),
      ).toThrow("source changed");
    } finally {
      rmSync(fixture, { recursive: true, force: true });
    }
  });
  test("accepts a clean report", () => {
    const state = sourceState();
    expect(
      validateReport(repo, state.paths, state.before, state.after, report(), state.policy),
    ).toBe(0);
  });
  test("rejects an unapproved clone", () => {
    const state = sourceState();
    const unresolved = validateReport(
      repo,
      state.paths,
      state.before,
      state.after,
      report(1),
      state.policy,
    );
    expect(() => assertNoUnapprovedClones(unresolved)).toThrow("unapproved clone");
  });
  test("accepts only the exact approved clone pair", () => {
    const state = sourceState();
    state.policy.exceptions.push(exactException());
    expect(
      validateReport(repo, state.paths, state.before, state.after, report(1), state.policy),
    ).toBe(0);
  });
  test("rejects stale source hashes and unmatched exceptions", () => {
    const stale = sourceState();
    const exception = exactException();
    exception.first.sha256 = "0".repeat(64);
    stale.policy.exceptions.push(exception);
    expect(() =>
      validateReport(repo, stale.paths, stale.before, stale.after, report(1), stale.policy),
    ).toThrow("stale exception");

    const unmatched = sourceState();
    unmatched.policy.exceptions.push(exactException());
    expect(() =>
      validateReport(
        repo,
        unmatched.paths,
        unmatched.before,
        unmatched.after,
        report(),
        unmatched.policy,
      ),
    ).toThrow("unmatched");
  });
}
