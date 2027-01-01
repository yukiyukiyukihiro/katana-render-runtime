import { expect, test } from "bun:test";
import { fidelityThresholdForPhase } from "./fidelity-phase";
import { runInputStateFidelity } from "./visual-state-fidelity";
export function registerKeepsFinal99HistoricalInterim90(): void {
  test("keeps final99, historical interim90, and explicit release95 thresholds distinct", () => {
    expect(fidelityThresholdForPhase("final", 99)).toBe(99);
    expect(fidelityThresholdForPhase("interim", 90)).toBe(90);
    expect(fidelityThresholdForPhase("release95", 95)).toBe(95);
    expect(() => fidelityThresholdForPhase("final", 90)).toThrow(/final.*99/);
    expect(() => fidelityThresholdForPhase("interim", 99)).toThrow(/interim.*90/);
    expect(() => fidelityThresholdForPhase("interim", 95)).toThrow(/interim.*90/);
    expect(() => fidelityThresholdForPhase("release95", 90)).toThrow(/release95.*95/);
    expect(() => fidelityThresholdForPhase("unrecognized" as never, 90)).toThrow(
      /unsupported.*phase/,
    );
  });
  test("rejects an unsupported input-state phase before starting captures", async () => {
    await expect(
      runInputStateFidelity("", "", 90, { phase: "unrecognized" } as never),
    ).rejects.toThrow(/unsupported.*phase/);
  });
}
