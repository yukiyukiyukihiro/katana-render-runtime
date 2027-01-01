import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import {
  assertBinaryUnchanged,
  parseSuiteOptions,
  runProbe,
  scopedOutputFilename,
  scrollPositionsMatch,
  validateViewportScrollCoverage,
  visualCaseStatus,
  visualFeatureStatus,
} from "./fidelity-suite";
import { coverageCases } from "./fidelity-suite-fixture-coverage-cases";
import { sha256File } from "./reference-capture";
export function registerHtmlMutationDuringKrr(): void {
  test("rejects mixing different probe builds in one capture suite", () => {
    expect(() => assertBinaryUnchanged("build-a", "build-a")).not.toThrow();
    expect(() => assertBinaryUnchanged("build-a", "build-b")).toThrow("binary changed");
  });
  test("requires a probe binary and accepts one fixture", () => {
    const options = parseSuiteOptions([
      "--binary",
      "target/debug/probe",
      "--input",
      "/tmp/fixture.html",
    ]);
    expect(options.binary).toContain("target/debug/probe");
    expect(options.input).toContain("/tmp/fixture.html");
    expect(options.viewport).toBeUndefined();
  });
  test("selects a supported diagnostic viewport and rejects unknown sizes", () => {
    const options = parseSuiteOptions(["--binary", "probe", "--viewport", "620x900"]);
    expect(options.viewport).toEqual({ width: 620, height: 900 });
    expect(() => parseSuiteOptions(["--binary", "probe", "--viewport", "620x720"])).toThrow(
      "supported viewport",
    );
    expect(() => parseSuiteOptions(["--binary", "probe", "--viewport", "620"])).toThrow(
      "supported viewport",
    );
    expect(() => parseSuiteOptions(["--binary", "probe", "--viewport", ""])).toThrow(
      "requires WIDTHxHEIGHT",
    );
    expect(scopedOutputFilename("full", "scores.json")).toBe("scores.json");
    expect(scopedOutputFilename("partial", "scores.json")).toBe("partial-scores.json");
  });
  test("rejects conflicting inputs and invalid thresholds", () => {
    expect(() =>
      parseSuiteOptions(["--binary", "probe", "--input", "one.html", "--inputs", "fixtures"]),
    ).toThrow();
    expect(() => parseSuiteOptions(["--binary", "probe", "--min-score", "101"])).toThrow();
  });
  test("requires matching scroll positions within the capture tolerance", () => {
    expect(scrollPositionsMatch(600, 600)).toBe(true);
    expect(scrollPositionsMatch(600, 600.009)).toBe(true);
    expect(scrollPositionsMatch(600, 600.011)).toBe(false);
  });
  test("final does not certify writing-mode from a matching visual capture alone", () => {
    const finalStatuses = {
      "font-family": visualFeatureStatus("font-family", true),
      "writing-mode": visualFeatureStatus("writing-mode", true),
    };
    expect(finalStatuses).toEqual({ "font-family": "passed", "writing-mode": "unverified" });
    expect(visualCaseStatus(finalStatuses)).toBe("unverified");
    expect(visualFeatureStatus("writing-mode", false)).toBe("failed");
    expect(visualFeatureStatus("writing-mode", true, true)).toBe("passed");
    expect(visualFeatureStatus("writing-mode", false, true)).toBe("failed");
  });
  test("retains viewport coverage failures without skipping invalid results", () => {
    for (const testCase of coverageCases()) {
      const [before] = testCase.results;
      if (!before) throw new Error(`missing ${testCase.name} input`);
      const originalError = before.error;
      validateViewportScrollCoverage(testCase.results, 1_000, 500);
      const [result] = testCase.results;
      if (!result) throw new Error(`missing ${testCase.name} result`);
      expect(result.passed).toBe(testCase.expectedPassed);
      if (!testCase.expectedPassed) expect(result.error).toBeTruthy();
      if (originalError) expect(result.error).toContain(originalError);
    }
    expect(() => validateViewportScrollCoverage([], 1_000, 500)).toThrow();
  });
  test("rejects an HTML mutation during the KRR probe", () => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), "krr-fidelity-probe-"));
    const input = path.join(directory, "fixture.html");
    const binary = path.join(directory, "probe.sh");
    fs.writeFileSync(input, "<p>before</p>");
    const sourceSha = sha256File(input);
    fs.writeFileSync(
      binary,
      `#!/bin/sh
while [ "$#" -gt 0 ]; do
  if [ "$1" = "--input" ]; then input="$2"; shift 2; else shift; fi
done
echo source_sha256=${sourceSha}
echo png=scroll-0.png scroll_y=0
echo png=scroll-600.png scroll_y=600
echo png=scroll-1800.png scroll_y=1800
echo png=scroll-1000000000.png scroll_y=6322
printf '<p>changed</p>' > "$input"
`,
    );
    fs.chmodSync(binary, 0o755);
    try {
      expect(() =>
        runProbe(
          {
            binary,
            input,
            inputs: directory,
            output: directory,
            minScore: 99,
          },
          input,
          path.join(directory, "krr"),
          { width: 1280, height: 900 },
        ),
      ).toThrow("HTML input changed");
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
  test("rejects a probe executable replaced during its run", () => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), "krr-probe-replacement-"));
    const input = path.join(directory, "fixture.html");
    const binary = path.join(directory, "probe.sh");
    fs.writeFileSync(input, "<p>stable input</p>");
    fs.writeFileSync(binary, '#!/bin/sh\nprintf "\\n# changed\\n" >> "$0"\n');
    fs.chmodSync(binary, 0o755);
    try {
      expect(() =>
        runProbe(
          { binary, input, inputs: directory, output: directory, minScore: 99 },
          input,
          directory,
          { width: 620, height: 900 },
        ),
      ).toThrow("binary changed");
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
}
