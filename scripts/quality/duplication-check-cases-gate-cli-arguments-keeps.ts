import { describe, expect, test } from "bun:test";
import { resolveCliArguments } from "./duplication-check";
import {
  protectedFileSnapshot,
  runDuplicationCli,
  withDuplicationCliFixture,
} from "./duplication-check-fixture-cli";
export function registerGateCliArgumentsKeeps(): void {
  describe("duplication gate CLI arguments", () => {
    test("keeps no arguments mapped to the existing gate", () => {
      expect(resolveCliArguments([])).toEqual({ kind: "run" });
    });

    test("accepts only the exact help argument", () => {
      expect(resolveCliArguments(["--help"])).toEqual({ kind: "help" });
      expect(resolveCliArguments(["--help", "--extra"])).toEqual({
        kind: "invalid",
        arguments: ["--help", "--extra"],
      });
    });

    const unsupportedArgumentCases: Array<[string, string[]]> = [
      ["single unknown option", ["--unknown"]],
      ["help combined with unknown option", ["--help", "--unknown"]],
    ];
    test.each(unsupportedArgumentCases)(
      "rejects unsupported arguments before running the gate: %s",
      (_label, args) => {
        withDuplicationCliFixture(({ repo, protectedFiles, output }) => {
          const before = protectedFileSnapshot(protectedFiles, output);
          const result = runDuplicationCli(repo, args);
          const stdout = new TextDecoder().decode(result.stdout);
          const stderr = new TextDecoder().decode(result.stderr);
          expect(result.exitCode).toBe(2);
          expect(stderr).toContain("Unknown or unsupported arguments:");
          expect(stderr).toContain("Usage: bun scripts/quality/duplication-check.ts [--help]");
          expect(stdout).toBe("");
          expect(stderr).not.toContain("duplication gate passed:");
          expect(protectedFileSnapshot(protectedFiles, output)).toEqual(before);
        });
      },
    );

    test("prints help and exits without changing reports or policy", () => {
      withDuplicationCliFixture(({ repo, protectedFiles, output }) => {
        const before = protectedFileSnapshot(protectedFiles, output);
        const result = runDuplicationCli(repo, ["--help"]);
        const stdout = new TextDecoder().decode(result.stdout);
        const stderr = new TextDecoder().decode(result.stderr);
        expect(result.exitCode).toBe(0);
        expect(stdout).toBe("Usage: bun scripts/quality/duplication-check.ts [--help]\n");
        expect(stderr).toBe("");
        expect(protectedFileSnapshot(protectedFiles, output)).toEqual(before);
      });
    });
  });
}
