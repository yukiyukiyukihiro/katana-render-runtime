import { expect } from "bun:test";
import fs from "node:fs";
export function assertTemporaryEnvironment(
  stdoutPath: string,
  tempRoot: string,
  parentTempEnvironment: Record<"TMPDIR" | "TMP" | "TEMP" | "PATH", string | undefined>,
) {
  const childEnvironment = JSON.parse(fs.readFileSync(stdoutPath, "utf8")) as {
    tempDir: string;
    TMPDIR: string | null;
    TMP: string | null;
    TEMP: string | null;
    PATH: string | null;
  };
  expect(childEnvironment.tempDir).toBe(tempRoot);
  expect(childEnvironment.PATH).toBe(parentTempEnvironment.PATH ?? null);
  if (process.platform === "win32") {
    expect(childEnvironment.TMP).toBe(tempRoot);
    expect(childEnvironment.TEMP).toBe(tempRoot);
    expect(childEnvironment.TMPDIR).toBe(parentTempEnvironment.TMPDIR ?? null);
  } else {
    expect(childEnvironment.TMPDIR).toBe(tempRoot);
    expect(childEnvironment.TMP).toBe(parentTempEnvironment.TMP ?? null);
    expect(childEnvironment.TEMP).toBe(parentTempEnvironment.TEMP ?? null);
  }
}
