import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import type { FileRecord } from "./native-build-receipt";
import { capacityData } from "./native-cli-managed-build-reader-fixture-capacity-data";
import {
  type Fixture,
  updateCapacityPreflight,
  updatePreflightCommand,
  verify,
} from "./native-cli-managed-build-reader-fixture-update-capacity-evidence-report";
import { createManagedReaderFixture } from "./native-cli-managed-build-test-fixture";
import { verifyManagedCapacity } from "./native-cli-managed-cargo";
export function registerLabelMutateMissingPreflight(): void {
  test("managed v1 receipt remains outside current v2 acceptance", () => {
    const f = createManagedReaderFixture();
    try {
      Object.assign(f.receipt, { schema: "krr-native-cli-managed-build-v1" });
      expect(() => verify(f)).toThrow();
    } finally {
      fs.rmSync(f.root, { recursive: true, force: true });
    }
  });
  test("managed preflight accepts the producer's validated retained debug profile", () => {
    const f = createManagedReaderFixture();
    try {
      updatePreflightCommand(f, (argv) => [
        ...argv,
        "--retain-profile",
        path.join(f.root, "target/debug"),
      ]);
      expect(verify(f).sourceFileCount).toBe(f.receipt.snapshotAfter.source.length);
    } finally {
      fs.rmSync(f.root, { recursive: true, force: true });
    }
  });
  for (const [label, update] of [
    ["duplicate root option", (argv: string[]) => [...argv, "--root", "/other"]],
    ["duplicate target option", (argv: string[]) => [...argv, "--target", "/other/target"]],
    ["extra dry-run option", (argv: string[]) => [...argv, "--dry-run"]],
    [
      "duplicate retain profile option",
      (argv: string[]) => {
        const targetIndex = argv.indexOf("--target");
        const target = argv[targetIndex + 1];
        if (target === undefined) return argv;
        return [
          ...argv,
          "--retain-profile",
          path.join(target, "debug"),
          "--retain-profile",
          path.join("/other", "target/debug"),
        ];
      },
    ],
  ] as const)
    test(`managed preflight rejects ${label}`, () => {
      const f = createManagedReaderFixture();
      try {
        verify(f);
        updatePreflightCommand(f, update);
        expect(() => verify(f)).toThrow(/capacity preflight admission argv differs/);
      } finally {
        fs.rmSync(f.root, { recursive: true, force: true });
      }
    });
  for (const [label, mutate] of [
    [
      "missing preflight pin",
      (f: Fixture) => Object.assign(f.receipt, { capacityPreflight: undefined }),
    ],
    [
      "accepted preflight file changed after its receipt pin",
      (f: Fixture) => fs.appendFileSync(f.receipt.capacityPreflight.path, "\n"),
    ],
    [
      "wrong preflight path",
      (f: Fixture) =>
        Object.assign(f.receipt, {
          capacityPreflight: {
            ...f.receipt.capacityPreflight,
            path: path.join(path.dirname(f.receiptPath), "other-preflight.json"),
          },
        }),
    ],
    [
      "missing cleanup sidecar pin",
      (f: Fixture) =>
        updateCapacityPreflight(f, (value) => {
          value.cleanupObservation = null;
        }),
    ],
    [
      "cleanup sidecar changed after pin",
      (f: Fixture) => {
        const preflight = JSON.parse(fs.readFileSync(f.receipt.capacityPreflight.path, "utf8")) as {
          cleanupObservation: FileRecord;
        };
        fs.appendFileSync(preflight.cleanupObservation.path, "\n");
      },
    ],
    [
      "cleanup sidecar bound to refresh path",
      (f: Fixture) =>
        updateCapacityPreflight(f, (value) => {
          const refresh = value.refreshObservation as FileRecord;
          value.cleanupObservation = refresh;
        }),
    ],
  ] as const) {
    test(`managed v2 receipt rejects ${label}`, () => {
      const f = createManagedReaderFixture(true);
      try {
        verify(f);
        mutate(f);
        expect(() => verify(f)).toThrow();
      } finally {
        fs.rmSync(f.root, { recursive: true, force: true });
      }
    });
  }
  test("managed phase pair accepts a clean bootstrap with an empty eligible baseline", () => {
    const f = createManagedReaderFixture();
    try {
      capacityData(f, "capacityBefore", (report) => {
        report.current_bytes = 0;
        report.baseline_eligible = true;
      });
      verifyManagedCapacity(f.root, f.observation.capacityBefore, f.observation.capacityAfter);
    } finally {
      fs.rmSync(f.root, { recursive: true, force: true });
    }
  });
}
