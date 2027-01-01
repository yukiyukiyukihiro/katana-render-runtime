import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { z } from "zod";
import { validateCapacityReport } from "./native-build-receipt";
import { writeFile } from "./native-classic-capture-test-fixture";
import { duplicateManagedFixtureJson } from "./native-cli-managed-build-input-test-fixture";
import { capturedActualCapacity } from "./native-cli-managed-build-reader-fixture-captured-actual-capacity";
import { verify } from "./native-cli-managed-build-reader-fixture-update-capacity-evidence-report";
import { createManagedReaderFixture } from "./native-cli-managed-build-test-fixture";
import { verifyManagedCapacity } from "./native-cli-managed-cargo";
import { read } from "./native-cli-managed-process";
export function registerCapturedActualCapacityRaw(): void {
  test("every managed JSON file boundary rejects duplicated decoded keys with physical pins", () => {
    const f = createManagedReaderFixture();
    try {
      verify(f);
      const paths = [
        f.receipt.observation.path,
        f.receipt.buildLifecycle.path,
        f.request.metadata.path,
        f.request.metadataObservation.path,
        f.request.sourceManifest.path,
        f.receipt.expectedSource.path,
        f.receipt.snapshotAfter.capacityAdmission.state.path,
        f.receipt.expectedProtectedRegistry.path,
        f.observation.capacityBefore.path,
      ];
      for (const file of paths) {
        const raw = fs.readFileSync(file, "utf8"),
          value = JSON.parse(raw) as { [key: string]: unknown };
        const key = Object.keys(value)[0];
        if (key === undefined) throw new Error("Unit boundary empty");
        const pin = writeFile(file, duplicateManagedFixtureJson(raw, key, true));
        expect(() => read(pin)).toThrow(/Duplicate managed JSON key/);
      }
    } finally {
      fs.rmSync(f.root, { recursive: true, force: true });
    }
  });
  test("captured actual managed capacity raw keeps missing availability rejected without fabricated fields", () => {
    const f = createManagedReaderFixture();
    try {
      const pins = capturedActualCapacity.map((capture) => {
        const pin = writeFile(
          path.join(f.root, "tmp", `captured-capacity.${capture.phase}.json`),
          capture.raw,
        );
        expect([pin.sha256, pin.size]).toEqual([capture.sha256, capture.size]);
        expect(
          Object.hasOwn(z.record(z.string(), z.unknown()).parse(read(pin)), "metric_available"),
        ).toBe(false);
        return pin;
      });
      const before = pins[0],
        after = pins[1];
      if (!before || !after) throw new Error("Missing captured actual capacity pair");
      const actualRoot = path.dirname(z.object({ target: z.string() }).parse(read(after)).target);
      expect(() => verifyManagedCapacity(actualRoot, before, after)).toThrow(
        /under-threshold repository target/,
      );
      expect(() =>
        validateCapacityReport(read(after), "captured actual after", actualRoot),
      ).toThrow(/under-threshold repository target/);
    } finally {
      fs.rmSync(f.root, { recursive: true, force: true });
    }
  });
}
