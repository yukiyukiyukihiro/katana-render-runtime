import { expect, test } from "bun:test";
import { fidelityAcceptancePlan, runFidelityAcceptance } from "./fidelity-acceptance-cli";
export function registerArgvArgvUnsupportedArgv(): void {
  test("returned capture plans cannot change the fixed routes", () => {
    const argv = ["dynamic-interim", "tmp/html-fidelity/dynamic-interim/test-build.jsonl"];
    const expected = fidelityAcceptancePlan(argv);
    const changed = fidelityAcceptancePlan(argv);
    if (changed.kind !== "dynamic" && changed.kind !== "input-state")
      throw new Error("expected dynamic capture route");
    changed.output = "alternative-output";
    changed.threshold = 99;
    if (changed.options) Object.assign(changed.options, { phase: "final" });
    expect(fidelityAcceptancePlan(argv)).toEqual(expected);
  });
  test.each([
    { argv: [] },
    { argv: ["unsupported"] },
    { argv: ["input-state-final"] },
    { argv: ["dynamic-interim", "tmp/html-fidelity/dynamic/test-build.jsonl"] },
    { argv: ["dynamic-final", ""] },
    { argv: ["dynamic-final", "tmp/html-fidelity/dynamic/test-build.jsonl", "--min-score", "90"] },
    { argv: ["reports-final", "--phase", "interim"] },
    { argv: ["reports-interim", "alternative-report.json"] },
  ])("rejects unsupported arguments %j before any capture", async ({ argv }) => {
    expect(() => fidelityAcceptancePlan(argv)).toThrow();
    await expect(runFidelityAcceptance(argv)).rejects.toThrow();
  });
}
