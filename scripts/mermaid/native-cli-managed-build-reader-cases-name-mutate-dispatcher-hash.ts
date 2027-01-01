import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { z } from "zod";
import { writeFile } from "./native-classic-capture-test-fixture";
import { capacityData } from "./native-cli-managed-build-reader-fixture-capacity-data";
import {
  type Fixture,
  replaceJustResolutionOutput,
  verify,
} from "./native-cli-managed-build-reader-fixture-update-capacity-evidence-report";
import { createManagedReaderFixture } from "./native-cli-managed-build-test-fixture";
import { verifyManagedCapacity } from "./native-cli-managed-cargo";
import { read } from "./native-cli-managed-process";
export function registerNameMutateDispatcherHash(): void {
  for (const field of [
    "removed",
    "cleanup_status",
    "actual_removed_bytes",
    "post_clean_bytes",
    "remaining_over_capacity",
    "baseline_eligible",
  ])
    test(`managed after measurement rejects injected execution field ${field}`, () => {
      const f = createManagedReaderFixture();
      try {
        const execution = z
          .record(z.string(), z.unknown())
          .parse(read(f.observation.capacityBefore));
        capacityData(f, "capacityAfter", (report) => {
          report[field] = execution[field];
        });
        expect(() => verify(f)).toThrow(/Unrecognized key/);
      } finally {
        fs.rmSync(f.root, { recursive: true, force: true });
      }
    });
  test("managed phase pair accepts execution before and plain measurement after in the synthetic reader", () => {
    const f = createManagedReaderFixture();
    try {
      expect(
        Object.hasOwn(
          z.record(z.string(), z.unknown()).parse(read(f.observation.capacityAfter)),
          "removed",
        ),
      ).toBe(false);
      verifyManagedCapacity(f.root, f.observation.capacityBefore, f.observation.capacityAfter);
      expect(verify(f).sourceFileCount).toBe(f.receipt.snapshotAfter.source.length);
    } finally {
      fs.rmSync(f.root, { recursive: true, force: true });
    }
  });
  test("managed v3 receipt binds the Rustup launchers and no-clean preflight FileRecord", () => {
    const f = createManagedReaderFixture();
    try {
      expect(f.receipt.schema).toBe("krr-native-cli-managed-build-v3");
      expect(f.receipt.capacityPreflight.path).toBe(
        path.join(path.dirname(f.receiptPath), "capacity-preflight.json"),
      );
      verify(f);
    } finally {
      fs.rmSync(f.root, { recursive: true, force: true });
    }
  });
  test("managed receipt resolves a logical Just symlink to the pinned native executable", () => {
    const f = createManagedReaderFixture(false, true);
    try {
      expect(f.receipt.snapshotAfter.toolLaunchers.just?.path).toMatch(/\/just$/);
      expect(verify(f).sourceFileCount).toBe(f.receipt.snapshotAfter.source.length);
    } finally {
      fs.rmSync(f.root, { recursive: true, force: true });
    }
  });
  test("managed receipt rejects a Just dispatcher whose delegated executable drifts", () => {
    const f = createManagedReaderFixture(false, true);
    try {
      const other = writeFile(
        path.join(f.root, "tmp/toolchain/other-just"),
        "different native Just",
      );
      fs.chmodSync(other.path, 0o700);
      replaceJustResolutionOutput(f, `${other.path}\n`);
      const dispatcher = f.receipt.snapshotAfter.toolLaunchers.just;
      if (dispatcher === undefined) throw new Error("Just dispatcher fixture missing");
      expect(fs.readFileSync(dispatcher.resolvedPath, "utf8")).toBe("unit Just dispatcher");
      expect(() => verify(f)).toThrow(/Just resolution target differs/);
    } finally {
      fs.rmSync(f.root, { recursive: true, force: true });
    }
  });
  test("managed receipt rejects multiline Just resolution output", () => {
    const f = createManagedReaderFixture(false, true);
    try {
      replaceJustResolutionOutput(
        f,
        `${f.receipt.snapshotAfter.tools.just.path}\n${f.receipt.snapshotAfter.tools.just.path}\n`,
      );
      expect(() => verify(f)).toThrow(/Just resolution output is not one path/);
    } finally {
      fs.rmSync(f.root, { recursive: true, force: true });
    }
  });
  for (const [name, mutate] of [
    [
      "dispatcher hash",
      (f: Fixture) => {
        const launcher = f.receipt.snapshotAfter.toolLaunchers.just;
        if (launcher === undefined) throw new Error("Just launcher fixture missing");
        launcher.sha256 = "0".repeat(64);
      },
    ],
    [
      "logical alias path",
      (f: Fixture) => {
        const launcher = f.receipt.snapshotAfter.toolLaunchers.just;
        if (launcher === undefined) throw new Error("Just launcher fixture missing");
        launcher.path = `${launcher.path}-other`;
      },
    ],
    [
      "resolution argv",
      (f: Fixture) => {
        const launcher = f.receipt.snapshotAfter.toolLaunchers.just;
        if (launcher === undefined) throw new Error("Just launcher fixture missing");
        launcher.resolutionArgv[2] = "OTHER_VARIABLE";
      },
    ],
  ] as const) {
    test(`managed receipt rejects altered Just ${name}`, () => {
      const f = createManagedReaderFixture(false, true);
      try {
        mutate(f);
        expect(() => verify(f)).toThrow();
      } finally {
        fs.rmSync(f.root, { recursive: true, force: true });
      }
    });
  }
}
