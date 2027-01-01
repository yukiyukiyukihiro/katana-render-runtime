import { expect, test } from "bun:test";
import { validateInventoryReport, validateReport } from "./duplication-check";
import { report } from "./duplication-check-fixture-cli";
import { exactException } from "./duplication-check-fixture-manifest";
import { repo, sourceState } from "./duplication-check-fixture-source-state";
import { policySchema } from "./duplication-schema";
export function registerRootValueTypeTypeof(): void {
  test.each([
    ["root", (value: ReturnType<typeof report>) => ({ ...value, skipLocal: true })],
    [
      "statistics",
      (value: ReturnType<typeof report>) => ({
        ...value,
        statistics: { ...value.statistics, unknown: true },
      }),
    ],
    [
      "duplicate",
      (value: ReturnType<typeof report>) => ({
        ...value,
        duplicates: value.duplicates.map((duplicate) => ({ ...duplicate, approved: true })),
      }),
    ],
    [
      "location",
      (value: ReturnType<typeof report>) => ({
        ...value,
        duplicates: value.duplicates.map((duplicate) => ({
          ...duplicate,
          firstFile: {
            ...duplicate.firstFile,
            startLoc: { ...duplicate.firstFile.startLoc, unknown: true },
          },
        })),
      }),
    ],
  ])("rejects unknown report keys at the %s boundary", (_, change) => {
    const state = sourceState();
    expect(() =>
      validateReport(repo, state.paths, state.before, state.after, change(report(1)), state.policy),
    ).toThrow("Unrecognized key");
  });
  test("rejects missing format statistics and inconsistent chunk ranges", () => {
    const state = sourceState();
    const incomplete = report();
    const { python: _python, ...formats } = incomplete.statistics.formats;
    expect(() =>
      validateInventoryReport(
        state.paths,
        { ...incomplete, statistics: { ...incomplete.statistics, formats } },
        state.policy,
      ),
    ).toThrow();
    const malformed = report(1);
    const duplicate = malformed.duplicates[0];
    if (!duplicate) throw new Error("fixture duplicate is missing");
    duplicate.firstFile.endLoc.line += 1;
    expect(() =>
      validateReport(repo, state.paths, state.before, state.after, malformed, state.policy),
    ).toThrow("chunk range");
  });
  test("rejects policy weakening and malformed nested exception identities", () => {
    const { policy } = sourceState();
    expect(() => policySchema.parse({ ...policy, skipLocal: true })).toThrow("Unrecognized key");
    expect(() => policySchema.parse({ ...policy, minLines: 7 })).toThrow();
    const exception = exactException();
    expect(() =>
      policySchema.parse({
        ...policy,
        exceptions: [{ ...exception, first: { ...exception.first, path: "../outside.rs" } }],
      }),
    ).toThrow();
    expect(() =>
      policySchema.parse({ ...policy, exceptions: [{ ...exception, reason: " " }] }),
    ).toThrow();
    expect(() =>
      policySchema.parse({
        ...policy,
        exceptions: [{ ...exception, first: { ...exception.first, sha256: "stale" } }],
      }),
    ).toThrow();
  });
  test("accepts inventory statistics only when every supported source is scanned", () => {
    const state = sourceState();
    expect(() => validateInventoryReport(state.paths, report(), state.policy)).not.toThrow();
    const incomplete = report();
    incomplete.statistics.formats.python.sources = 0;
    expect(() => validateInventoryReport(state.paths, incomplete, state.policy)).toThrow(
      "source count",
    );
  });
}
