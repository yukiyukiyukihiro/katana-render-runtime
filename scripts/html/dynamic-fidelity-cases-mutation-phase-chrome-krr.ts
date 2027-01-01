import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { captureDynamicStatePair, captureKrrState, readKrrDynamicState } from "./dynamic-fidelity";
import {
  SOURCE_COMMENT,
  withDynamicFixture,
} from "./dynamic-fidelity-fixture-unknown-timer-diagnostic";
import type { JsonValue } from "./dynamic-state";
import { readExpectedState } from "./feature-catalog";
import { sha256File } from "./reference-capture";
export function registerMutationPhaseChromeKrr(): void {
  for (const mutationPhase of ["chrome", "krr"] as const) {
    test(`rejects a non-painted comment mutation during ${mutationPhase} capture`, async () => {
      await withDynamicFixture(async (fixture) => {
        const originalSha = sha256File(fixture);
        const expected = readExpectedState(fixture);
        let krrCaptures = 0;
        const mutate = (): JsonValue => {
          fs.appendFileSync(fixture, SOURCE_COMMENT);
          expect(sha256File(fixture)).not.toBe(originalSha);
          expect(readExpectedState(fixture)).toEqual(expected);
          return expected;
        };
        await expect(
          captureDynamicStatePair(
            fixture,
            async () => (mutationPhase === "chrome" ? mutate() : expected),
            () => {
              krrCaptures += 1;
              return mutationPhase === "krr" ? mutate() : expected;
            },
          ),
        ).rejects.toThrow("HTML input SHA changed");
        expect(krrCaptures).toBe(mutationPhase === "chrome" ? 0 : 1);
      });
    });
  }
  test("rejects failed Chrome capture without starting KRR", async () => {
    await withDynamicFixture(async (fixture) => {
      let krrStarted = false;
      await expect(
        captureDynamicStatePair(
          fixture,
          async () => {
            throw new Error("Chrome capture failed");
          },
          () => {
            krrStarted = true;
            return null;
          },
        ),
      ).rejects.toThrow("Chrome capture failed");
      expect(krrStarted).toBe(false);
    });
  });
  test("rejects changed pinned input before touching the KRR executable", async () => {
    await withDynamicFixture((fixture, directory) => {
      const pinnedSha = sha256File(fixture);
      fs.appendFileSync(fixture, SOURCE_COMMENT);
      expect(() =>
        captureKrrState(
          path.join(directory, "missing-probe"),
          fixture,
          "null",
          path.join(directory, "unused-report.json"),
          "dynamic-dom",
          { width: 1280, height: 900 },
          pinnedSha,
        ),
      ).toThrow("HTML input SHA changed");
    });
  });
  test("rejects a producer report hash differing from the pinned HTML", async () => {
    await withDynamicFixture((fixture, directory) => {
      const reportPath = path.join(directory, "report.json");
      const capturePath = path.join(directory, "capture.png");
      const sourceSha = sha256File(fixture);
      const state = readExpectedState(fixture);
      const report = {
        executionNonce: "capture-nonce",
        htmlSha256: sourceSha,
        binarySha256: "b".repeat(64),
        state,
        capturePath,
      };
      fs.writeFileSync(capturePath, "unit capture-presence artifact");
      fs.writeFileSync(reportPath, JSON.stringify(report));
      expect(
        readKrrDynamicState(reportPath, report.executionNonce, sourceSha, report.binarySha256),
      ).toEqual(state);
      fs.appendFileSync(fixture, SOURCE_COMMENT);
      fs.writeFileSync(reportPath, JSON.stringify({ ...report, htmlSha256: sha256File(fixture) }));
      expect(() =>
        readKrrDynamicState(reportPath, report.executionNonce, sourceSha, report.binarySha256),
      ).toThrow("Stale dynamic report");
    });
  });
}
