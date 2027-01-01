import { expect, test } from "bun:test";
import fs from "node:fs";
import { validateNativeCapacityProtection } from "./native-build-receipt";
import { createCapacityProtectionFixture } from "./native-render-provenance-fixture-capacity-protection";
import { capacityProtectionNegatives } from "./native-render-provenance-fixture-capacity-protection-negatives";
export function registerRefCount3444(): void {
  for (const refCount of [1, 2, 34, 44]) {
    test(`capacity protection binds all ${refCount} registry references`, () => {
      const fixture = createCapacityProtectionFixture(refCount);
      try {
        expect(
          validateNativeCapacityProtection(
            fixture.proof,
            fixture.build,
            fixture.artifact,
            fixture.request,
          ),
        ).toBe(fixture.environmentValue);
        fixture.proof.parentEnvironmentValue = fixture.environmentValue;
        expect(
          validateNativeCapacityProtection(
            fixture.proof,
            fixture.build,
            fixture.artifact,
            fixture.request,
          ),
        ).toBe(fixture.environmentValue);
      } finally {
        fs.rmSync(fixture.root, { recursive: true, force: true });
      }
    });
  }
  test("capacity protection legacy absence remains optional but env or pins cannot downgrade", () => {
    const fixture = createCapacityProtectionFixture();
    try {
      expect(() =>
        validateNativeCapacityProtection(
          undefined,
          fixture.build,
          fixture.artifact,
          fixture.request,
        ),
      ).toThrow("Native capacity protection evidence is missing");
      const legacyBuild = { environment: {} };
      const legacyArtifact = { ownedCargo: { environment: {} }, pinsBefore: {}, pinsAfter: {} };
      const legacyRequest = { environment: {}, buildEnvironment: {}, pins: {} };
      expect(
        validateNativeCapacityProtection(undefined, legacyBuild, legacyArtifact, legacyRequest),
      ).toBeUndefined();
    } finally {
      fs.rmSync(fixture.root, { recursive: true, force: true });
    }
  });
  for (const [label, mutate] of capacityProtectionNegatives) {
    test(`capacity protection rejects ${label}`, () => {
      const fixture = createCapacityProtectionFixture();
      try {
        mutate(fixture);
        expect(() =>
          validateNativeCapacityProtection(
            fixture.proof,
            fixture.build,
            fixture.artifact,
            fixture.request,
          ),
        ).toThrow();
      } finally {
        fs.rmSync(fixture.root, { recursive: true, force: true });
      }
    });
  }
}
