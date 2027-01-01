import { expect, test } from "bun:test";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import type { FontInstanceSetDifference } from "./catalog-font-equivalence";
import {
  compareChromiumFontInstancesToLayoutRuns,
  compareChromiumFontInstanceToLayoutRuns,
} from "./catalog-font-equivalence";
import { chromiumFaces } from "./catalog-font-equivalence-chromium-faces";
import type { ChromiumFontInstance } from "./chromium-font-trace";
export function registerComparesChromiumInstancesComplete(): void {
  test("compares Chromium instances with complete KRR applied design coordinates", () => {
    const context1 = chromiumFaces();
    const { variable, complete, face, regularCoordinates, regular, fileSha256 } = context1;

    const cases = [
      {
        name: "SFNS-like four-axis instance",
        instance: variable,
        runs: complete,
        established: true,
      },
      {
        name: "static empty instance",
        instance: { ...variable, fvarTablePresent: false, axes: [], coordinates: [] },
        runs: [],
        established: true,
      },
      { name: "axis missing", instance: variable, runs: complete.slice(1), established: false },
      {
        name: "axis extra",
        instance: variable,
        runs: [...complete, { tag: "slnt", value: 0 }],
        established: false,
      },
      {
        name: "axis value differs",
        instance: variable,
        runs: complete.map((item) => (item.tag === "wght" ? { ...item, value: 701 } : item)),
        established: false,
      },
      {
        name: "physical file differs",
        instance: { ...variable, physicalFileSHA256: "0".repeat(64) },
        runs: complete,
        established: false,
      },
      {
        name: "physical face differs",
        instance: { ...variable, physicalFaceTtcIndex: 1 },
        runs: complete,
        established: false,
      },
      { name: "no layout observation", instance: variable, runs: undefined, established: false },
    ];
    for (const fixture of cases) {
      expect(
        compareChromiumFontInstanceToLayoutRuns(fixture.instance, [face(fixture.runs)]),
      ).toMatchObject({
        established: fixture.established,
      });
    }
    const mixedFaces = [face(complete), face(regularCoordinates)];
    expect(compareChromiumFontInstanceToLayoutRuns(variable, mixedFaces)).toMatchObject({
      established: true,
    });
    expect(compareChromiumFontInstancesToLayoutRuns([variable, regular], mixedFaces)).toMatchObject(
      {
        established: true,
      },
    );
    expect(compareChromiumFontInstancesToLayoutRuns([variable], mixedFaces)).toMatchObject({
      established: false,
    });
    expect(
      compareChromiumFontInstancesToLayoutRuns([variable, regular], [face(complete)]),
    ).toMatchObject({ established: false });

    const orderedCoordinates = ({ coordinates }: ChromiumFontInstance) =>
      coordinates
        .map(({ identifier, value }) => [identifier, value] as const)
        .sort(([left], [right]) => left - right);
    const differences: FontInstanceSetDifference[] = [];
    const mismatch = compareChromiumFontInstancesToLayoutRuns(
      [variable],
      [face(regularCoordinates)],
      (difference) => differences.push(difference),
    );
    expect(mismatch).toEqual({
      established: false,
      reason: "Chrome and KRR font instance sets differ",
    });
    expect(differences).toEqual([
      {
        chromeCount: 1,
        krrCount: 1,
        groups: [
          {
            faceOrdinal: 0,
            faceIndex: 0,
            chromeOnly: [orderedCoordinates(variable)],
            krrOnly: [orderedCoordinates(regular)],
          },
        ],
        truncated: false,
      },
    ]);
    expect(JSON.stringify(differences[0])).not.toContain(fileSha256);

    const completeDifferences: FontInstanceSetDifference[] = [];
    expect(
      compareChromiumFontInstancesToLayoutRuns([variable, regular], mixedFaces, (difference) =>
        completeDifferences.push(difference),
      ),
    ).toEqual({ established: true, reason: null });
    expect(completeDifferences).toEqual([]);

    const otherPath = path.resolve(
      "crates/katana-render-runtime/assets/test-fixtures/font-probes/recursive-latin-crsv-normal.ttf",
    );
    const otherSha256 = createHash("sha256").update(fs.readFileSync(otherPath)).digest("hex");
    const physicalDifferences: FontInstanceSetDifference[] = [];
    compareChromiumFontInstancesToLayoutRuns(
      [variable],
      [{ ...face(complete), filePath: otherPath, fileSha256: otherSha256 }],
      (difference) => physicalDifferences.push(difference),
    );
    expect(physicalDifferences[0]?.groups).toHaveLength(2);
    expect(physicalDifferences[0]?.groups.flatMap((group) => group.chromeOnly)).toEqual([
      orderedCoordinates(variable),
    ]);
    expect(physicalDifferences[0]?.groups.flatMap((group) => group.krrOnly)).toEqual([
      orderedCoordinates(variable),
    ]);

    const axes = Array.from({ length: 33 }, (_, identifier) => ({
      identifier,
      minimum: 0,
      maximum: 16,
    }));
    const bounded: FontInstanceSetDifference[] = [];
    compareChromiumFontInstancesToLayoutRuns(
      Array.from({ length: 17 }, (_, index) => ({
        ...variable,
        axes,
        coordinates: axes.map(({ identifier }) => ({
          identifier,
          value: identifier === 0 ? index : 0,
        })),
      })),
      [face([])],
      (difference) => bounded.push(difference),
    );
    expect(bounded[0]).toMatchObject({ chromeCount: 17, krrCount: 1, truncated: true });
    expect(bounded[0]?.groups).toHaveLength(1);
    expect(bounded[0]?.groups[0]?.chromeOnly).toHaveLength(16);
    expect(
      bounded[0]?.groups
        .flatMap((group) => [...group.chromeOnly, ...group.krrOnly])
        .every((variation) => variation.length <= 32),
    ).toBe(true);

    const groupBounded: FontInstanceSetDifference[] = [];
    compareChromiumFontInstancesToLayoutRuns(
      Array.from({ length: 17 }, (_, index) => ({
        ...variable,
        physicalFileSHA256: index.toString(16).padStart(64, "0"),
      })),
      [face([])],
      (difference) => groupBounded.push(difference),
    );
    expect(groupBounded[0]).toMatchObject({ chromeCount: 17, krrCount: 1, truncated: true });
    expect(groupBounded[0]?.groups).toHaveLength(16);
  });
}
