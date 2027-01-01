import { expect, test } from "bun:test";
import { fidelityAcceptancePlan } from "./fidelity-acceptance-cli";
export function registerInputStateFinalInput(): void {
  test("binds fresh capture and report paths to one validated root", () => {
    const root = "tmp/html-fidelity-runs/example";
    const output = `${root}/dynamic-interim`;
    expect(
      fidelityAcceptancePlan(["dynamic-interim", `${output}/test-build.jsonl`, "--run-root", root]),
    ).toEqual({
      kind: "dynamic",
      output,
      buildReport: `${output}/test-build.jsonl`,
      threshold: 90,
      options: { phase: "interim" },
    });
    expect(fidelityAcceptancePlan(["reports-interim", "--run-root", root])).toEqual({
      kind: "reports",
      phase: "interim",
      visualReport: `${root}/interim/interim-visual-feature-results.json`,
      scriptReport: `${output}/interim-script-feature-results.json`,
    });
    expect(() =>
      fidelityAcceptancePlan([
        "dynamic-interim",
        "tmp/html-fidelity/dynamic-interim/test-build.jsonl",
        "--run-root",
        root,
      ]),
    ).toThrow();
    expect(() =>
      fidelityAcceptancePlan(["reports-interim", "--run-root", "tmp/html-fidelity-runs/../other"]),
    ).toThrow();
  });
  test.each([
    ["input-state-final", "input-state", "tmp/html-fidelity/input-state", 99, undefined],
    [
      "input-state-interim",
      "input-state",
      "tmp/html-fidelity/input-state-interim",
      90,
      { phase: "interim" },
    ],
    [
      "input-state-release95",
      "input-state",
      "tmp/html-fidelity/input-state-release95",
      95,
      { phase: "release95" },
    ],
    ["dynamic-final", "dynamic", "tmp/html-fidelity/dynamic", 99, undefined],
    ["dynamic-interim", "dynamic", "tmp/html-fidelity/dynamic-interim", 90, { phase: "interim" }],
    [
      "dynamic-release95",
      "dynamic",
      "tmp/html-fidelity/dynamic-release95",
      95,
      { phase: "release95" },
    ],
  ] as const)(
    "%s binds its fixed input, output, score and phase",
    (mode, kind, output, threshold, options) => {
      const buildReport = `${output}/test-build.jsonl`;
      const expected = { kind, buildReport, output, threshold, ...(options ? { options } : {}) };
      expect(fidelityAcceptancePlan([mode, buildReport])).toEqual(expected);
    },
  );
  test("catalog capture routes only an explicit build, exact plan and output", () => {
    expect(
      fidelityAcceptancePlan([
        "catalog-stage90-capture",
        "tmp/html-fidelity/catalog/test-build.jsonl",
        "tmp/html-fidelity/catalog/exact84-plan.json",
        "tmp/html-fidelity/catalog/captures",
      ]),
    ).toEqual({
      kind: "catalog-stage90-capture",
      buildReport: "tmp/html-fidelity/catalog/test-build.jsonl",
      conditionPlan: "tmp/html-fidelity/catalog/exact84-plan.json",
      output: "tmp/html-fidelity/catalog/captures",
      threshold: 90,
      acceptance: false,
    });
    expect(() => fidelityAcceptancePlan(["catalog-stage90-capture", "build.jsonl"])).toThrow();
    expect(() =>
      fidelityAcceptancePlan([
        "catalog-stage90-capture",
        "build.jsonl",
        "plan.json",
        "out",
        "extra",
      ]),
    ).toThrow();
  });
  test("catalog diagnostic capture accepts unique observer selections for canonical plan validation", () => {
    const argv = [
      "catalog-stage90-diagnostic-capture",
      "build.jsonl",
      "plan.json",
      "out",
      "--diagnostic-conditions",
      "decoration/translucent/960x720@1",
      "events/expected-state/960x720@1",
      "--chrome-executable",
      "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
      "--chrome-executable-sha256",
      "a".repeat(64),
      "--font-observer",
    ];
    expect(fidelityAcceptancePlan(argv)).toMatchObject({
      kind: "catalog-stage90-diagnostic-capture",
      acceptance: false,
      diagnosticConditions: argv.slice(5, 7),
      chromeExecutable: { fontObserver: true },
    });
    expect(
      fidelityAcceptancePlan(argv.filter((value) => value !== "events/expected-state/960x720@1")),
    ).toMatchObject({ diagnosticConditions: ["decoration/translucent/960x720@1"] });
    const duplicate = [...argv];
    duplicate.splice(7, 0, "events/expected-state/960x720@1");
    expect(() => fidelityAcceptancePlan(duplicate)).toThrow();
  });
}
