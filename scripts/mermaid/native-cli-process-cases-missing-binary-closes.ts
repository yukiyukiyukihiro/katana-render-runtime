import { expect } from "bun:test";
import fs from "node:fs";
export function assertStreamFailure(failure: unknown, missingBinary: boolean, stdout: string) {
  expect(failure).toBeInstanceOf(AggregateError);
  if (!(failure instanceof AggregateError)) throw new Error("Expected stream cleanup failure");
  expect(failure.message).toContain("EBADF");
  expect(failure.cause instanceof Error ? failure.cause.message : "").toContain(
    missingBinary ? "ENOENT" : "EBADF",
  );
  if (missingBinary) {
    expect(
      failure.errors.some(
        (error: unknown) => error instanceof Error && error.message.includes("ENOENT"),
      ),
    ).toBe(true);
    expect(failure.cause).toBeInstanceOf(Error);
  } else {
    expect(fs.readFileSync(stdout, "utf8").trim()).toMatch(/^\d+\.\d+\.\d+/);
  }
}
