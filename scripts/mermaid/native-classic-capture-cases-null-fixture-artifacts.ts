import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import {
  CLASSIC_CLI_ATTESTATION_SCOPE,
  LEGACY_CLI_ATTESTATION_SCOPE,
  verifyNativeClassicCapture,
} from "./native-classic-capture";
import { cases } from "./native-classic-capture-fixture-cases";
import {
  type CaptureFixture,
  replaceRequest,
  syncManifest,
  validate,
  withFixture,
} from "./native-classic-capture-test-fixture";
export function registerNullFixtureArtifacts(): void {
  test.each([false, true])("CLI strict capture accepts physical normal/Zen bytes: %s", (zen) => {
    withFixture((f) => {
      const result = verifyNativeClassicCapture(f.envelope, f.artifactDir, f.source);
      expect(result.capture.programs).toHaveLength(zen ? 5 : 4);
      expect(result.capture.acceptedConsumerClosure).toBe(false);
      expect(f.attestation.actualExit).toBeNull();
      expect(() => validate(f)).not.toThrow();
    }, zen);
  });
  test("CLI legacy capture absence retains the exact old scope", () => {
    withFixture((f) => {
      delete f.artifacts.classicCapture;
      f.attestation.scope = LEGACY_CLI_ATTESTATION_SCOPE;
      expect(() => validate(f)).not.toThrow();
      f.attestation.scope = CLASSIC_CLI_ATTESTATION_SCOPE;
      expect(() => validate(f)).toThrow();
    });
  });
  test.each(cases.map(([name, mutate, refresh]) => [name, mutate, refresh ?? true] as const))(
    "strict capture rejects %s after coherent manifest refresh",
    (_name, mutate, refresh) => {
      withFixture((f) => {
        mutate(f);
        if (refresh !== false) syncManifest(f);
        expect(() => validate(f)).toThrow();
      });
    },
  );
  test.each([
    [
      "null capture",
      (f: CaptureFixture) => {
        f.artifacts.classicCapture = null;
      },
    ],
    [
      "invalid capture with legacy scope",
      (f: CaptureFixture) => {
        f.artifacts.classicCapture = {};
        f.attestation.scope = LEGACY_CLI_ATTESTATION_SCOPE;
      },
    ],
    [
      "capture with legacy scope",
      (f: CaptureFixture) => {
        f.attestation.scope = LEGACY_CLI_ATTESTATION_SCOPE;
      },
    ],
    [
      "CLI actualExit zero",
      (f: CaptureFixture) => {
        f.attestation.actualExit = 0;
      },
    ],
    [
      "unknown scope",
      (f: CaptureFixture) => {
        f.attestation.scope = `${CLASSIC_CLI_ATTESTATION_SCOPE} `;
      },
    ],
  ])("CLI strict branch rejects %s without fallback", (_name, mutate) => {
    withFixture((f) => {
      mutate(f);
      expect(() => validate(f)).toThrow();
    });
  });
  test("strict reader rejects symlink in artifact directory ancestry", () => {
    withFixture((f) => {
      const moved = path.join(f.root, "moved-artifacts");
      fs.renameSync(f.artifactDir, moved);
      fs.symlinkSync(moved, f.artifactDir);
      expect(() => validate(f)).toThrow();
    });
  });
  test("Zen capture cannot be relabelled normal with a refreshed request", () => {
    withFixture((f) => {
      f.request.diagramType = "flowchart";
      replaceRequest(f);
      syncManifest(f);
      expect(() => validate(f)).toThrow();
    }, true);
  });
}
