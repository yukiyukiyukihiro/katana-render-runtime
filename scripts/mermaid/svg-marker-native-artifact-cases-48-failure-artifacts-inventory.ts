import { expect, test } from "bun:test";
import { inspectNativeFailureArtifacts } from "./svg-marker-native-artifact";
import { artifactMutations } from "./svg-marker-native-artifact-fixture-mutations";
import { withFixture } from "./svg-marker-native-artifact-fixture-update-first-metadata";
export function register48FailureArtifactsInventory(): void {
  test("matches all 48 native failure artifacts to inventory input, reference, and dimensions", () => {
    withFixture((fixture) => {
      const artifacts = inspectNativeFailureArtifacts(
        fixture.artifactRoot,
        fixture.repoRoot,
        fixture.inventory,
      );
      expect(artifacts.size).toBe(48);
      expect(artifacts.get("tests/painting/marker/percent-values.svg")).toMatchObject({
        width: 300,
        height: 150,
        differentPixels: 1,
      });
    });
  });
  test.each(artifactMutations)(
    "rejects invalid native failure artifact inventory: %s",
    (_label, mutate, expectedError) => {
      withFixture((fixture) => {
        const artifactRoot = mutate(fixture);
        expect(() =>
          inspectNativeFailureArtifacts(artifactRoot, fixture.repoRoot, fixture.inventory),
        ).toThrow(expectedError);
      });
    },
  );
}
