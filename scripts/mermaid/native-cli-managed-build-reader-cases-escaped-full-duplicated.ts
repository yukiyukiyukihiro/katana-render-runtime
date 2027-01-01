import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import {
  assertCurrentGitSourceSet,
  digestStringRecord,
  verifyNativeBuildReceipt,
} from "./native-build-receipt";
import { writeFile } from "./native-classic-capture-test-fixture";
import { duplicateManagedFixtureJson } from "./native-cli-managed-build-input-test-fixture";
import { negatives } from "./native-cli-managed-build-reader-fixture-negatives";
import {
  observation,
  verify,
} from "./native-cli-managed-build-reader-fixture-update-capacity-evidence-report";
import { createManagedReaderFixture } from "./native-cli-managed-build-test-fixture";
import { parseManagedJson } from "./native-cli-managed-json";
export function registerEscapedFullDuplicated(): void {
  test("full managed reader accepts an explicitly synthetic data graph; native remains unproved", () => {
    const fixture = createManagedReaderFixture();
    try {
      const result = verify(fixture);
      expect(result.sourceFileCount).toBe(fixture.receipt.snapshotAfter.source.length);
      expect(result.binarySha256).toBe(fixture.receipt.binary.sha256);
      expect(fixture.receipt.scope.effectiveCompilerReadsProved).toBe(false);
      expect(fixture.receipt.scope.registryAtomicityProved).toBe(false);
    } finally {
      fs.rmSync(fixture.root, { recursive: true, force: true });
    }
  });
  test("managed reader rejects a legacy empty Rust facts host receipt", () => {
    const fixture = createManagedReaderFixture();
    try {
      fixture.receipt.hostPrebuild.receipt = writeFile(
        fixture.receipt.hostPrebuild.receipt.path,
        JSON.stringify({ schema: "krr-rust-facts-host-v1", status: "prepared" }),
      );
      expect(() => verify(fixture)).toThrow(/krr-rust-facts-host\/v2/);
    } finally {
      fs.rmSync(fixture.root, { recursive: true, force: true });
    }
  });
  test("managed current source query uses pinned Git despite a fake parent PATH", () => {
    const fixture = createManagedReaderFixture();
    try {
      const directory = path.join(fixture.root, "tmp/fake-parent");
      fs.mkdirSync(directory);
      const fake = path.join(directory, "git");
      fs.writeFileSync(fake, "#!/bin/sh\nexit 99\n");
      fs.chmodSync(fake, 0o700);
      const snapshot = fixture.receipt.snapshotAfter;
      const environment = {
        ...snapshot.environment,
        PATH: `${directory}${path.delimiter}${snapshot.environment.PATH ?? ""}`,
      };
      expect(() =>
        assertCurrentGitSourceSet(
          fixture.root,
          snapshot.source,
          snapshot.tools.git.path,
          environment,
        ),
      ).not.toThrow();
      expect(verify(fixture).sourceFileCount).toBe(fixture.receipt.snapshotAfter.source.length);
    } finally {
      fs.rmSync(fixture.root, { recursive: true, force: true });
    }
  });
  for (const [label, mutate, expected] of negatives) {
    test(`full managed reader rejects ${label} after the same valid baseline`, () => {
      const fixture = createManagedReaderFixture();
      try {
        verify(fixture);
        mutate(fixture);
        expect(() => verify(fixture)).toThrow(expected);
      } finally {
        fs.rmSync(fixture.root, { recursive: true, force: true });
      }
    });
  }
  for (const escaped of [false, true]) {
    test(`full managed reader rejects duplicated request schema; escaped=${escaped}`, () => {
      const f = createManagedReaderFixture();
      try {
        verify(f);
        f.receipt.request = writeFile(
          f.receipt.request.path,
          duplicateManagedFixtureJson(
            fs.readFileSync(f.receipt.request.path, "utf8"),
            "schema",
            escaped,
          ),
        );
        f.observation.request = f.receipt.request;
        observation(f);
        const env = f.receipt.buildObservation.environment;
        env.KRR_NATIVE_CLI_GUARD_REQUEST_SHA256 = f.receipt.request.sha256;
        f.receipt.buildObservation.environmentSha256 = digestStringRecord(env);
        const life = JSON.parse(fs.readFileSync(f.receipt.buildLifecycle.path, "utf8"));
        life.nativeRawFdClosure.environment = env;
        life.nativeRawFdClosure.environmentSha256 = digestStringRecord(env);
        f.receipt.buildLifecycle = writeFile(f.receipt.buildLifecycle.path, JSON.stringify(life));
        expect(() => verify(f)).toThrow(/Duplicate managed JSON key: schema/);
      } finally {
        fs.rmSync(f.root, { recursive: true, force: true });
      }
    });
    test(`managed declaration cannot escape to legacy through duplicate schema; escaped=${escaped}`, () => {
      const f = createManagedReaderFixture();
      try {
        verify(f);
        const raw = JSON.stringify(f.receipt);
        const spelling = escaped ? '"\\u0073chema"' : '"schema"';
        writeFile(f.receiptPath, `${raw.slice(0, -1)},${spelling}:"krr-native-build-receipt-v1"}`);
        expect(() =>
          verifyNativeBuildReceipt(f.receiptPath, f.binaryPath, f.runtimePath, f.root),
        ).toThrow(/Duplicate managed JSON key: schema/);
        expect(() =>
          parseManagedJson(String.raw`{"environment":{"PATH":"a","P\u0041TH":"b"}}`, "unit"),
        ).toThrow(/Duplicate managed JSON key: PATH/);
      } finally {
        fs.rmSync(f.root, { recursive: true, force: true });
      }
    });
  }
}
