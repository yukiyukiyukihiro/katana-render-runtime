import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import type { JsonObject } from "./catalog-font-equivalence-fixture-json-object";
import type { ChromiumFontInstance } from "./chromium-font-trace";
export function chromiumFaces() {
  const filePath = path.resolve("crates/katana-render-runtime/assets/fonts/NotoSans-Regular.ttf");
  const fileSha256 = createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
  const face = (coordinates: { tag: string; value: number }[] | undefined): JsonObject => {
    const base: JsonObject = {
      scope: "capture",
      family: "Fixture",
      source: "captured-font",
      filePath,
      fileSha256,
      faceIndex: 0,
      selected: true,
      fileBytesVerified: true,
    };
    return coordinates === undefined
      ? base
      : {
          ...base,
          layoutRuns: [
            {
              paintCall: 1,
              treePath: "root/0",
              faceId: "face-0",
              glyphCount: 1,
              layoutVariations: coordinates,
              derivedEffectiveVariations: coordinates,
              derivedAppliedDesignCoordinates: coordinates,
              derivedNormalizedCoords: coordinates.map(() => 0),
            },
          ],
        };
  };
  const variable: ChromiumFontInstance = {
    processId: 1,
    processRole: "renderer",
    physicalFileSHA256: fileSha256,
    physicalFaceTtcIndex: 0,
    postScriptName: "Fixture-Variable",
    fvarTablePresent: true,
    axes: [
      { identifier: 2003265652, minimum: 100, maximum: 900 },
      { identifier: 1869640570, minimum: 8, maximum: 72 },
      { identifier: 2003072104, minimum: 50, maximum: 200 },
      { identifier: 1196572996, minimum: -200, maximum: 1000 },
    ],
    coordinates: [
      { identifier: 2003265652, value: 700 },
      { identifier: 1869640570, value: 14 },
      { identifier: 2003072104, value: 100 },
      { identifier: 1196572996, value: 400 },
    ],
    paintSerials: [1],
    join: { retainedPaintCount: 1, strikeCacheCount: 1, scalerFontCount: 1 },
  };
  const complete = [
    { tag: "wght", value: 700 },
    { tag: "opsz", value: 14 },
    { tag: "wdth", value: 100 },
    { tag: "GRAD", value: 400 },
  ];
  const regularCoordinates = complete.map((item) =>
    item.tag === "wght" ? { ...item, value: 400 } : item,
  );
  const regular = {
    ...variable,
    coordinates: variable.coordinates.map((item) =>
      item.identifier === 2003265652 ? { ...item, value: 400 } : item,
    ),
  };

  return { fileSha256, face, variable, complete, regularCoordinates, regular };
}
