import { expect, test } from "bun:test";
import type { JsonObject } from "./raster-json-input";
import {
  createRasterProductionReceipt,
  type RasterPairObservation,
  rasterSha256,
  verifyRasterProductionBinding,
} from "./raster-production-binding";
import { hash, sample, WHITE_PNG } from "./raster-production-binding-fixture-sample";
export function registerIncompleteBrowserIdentityDom(): void {
  test("rejects missing or duplicate observed fixture inventory", () => {
    const data = sample();
    for (const pairs of [[], [data.pair, data.pair]]) {
      expect(() =>
        verifyRasterProductionBinding(data.bytes, data.trusted, pairs, data.endpoints),
      ).toThrow("Observed exact fixture inventory mismatch");
    }
  });
  for (const field of ["sourceSvg", "renderedSvg"] as const) {
    test(`rejects different physical ${field}`, () => {
      const data = sample();
      expect(() =>
        verifyRasterProductionBinding(
          data.bytes,
          data.trusted,
          [{ ...data.pair, [field]: Buffer.from("different SVG") }],
          data.endpoints,
        ),
      ).toThrow("SVG differs from trusted raster input");
    });
  }
  test("rejects published PNG differing from screenshot bytes", () => {
    const data = sample();
    expect(() =>
      verifyRasterProductionBinding(
        data.bytes,
        data.trusted,
        [{ ...data.pair, publishedPng: WHITE_PNG }],
        data.endpoints,
      ),
    ).toThrow("PNG differs from trusted raster output");
  });
  test("rejects config, dimensions, source provenance and capture state drift", () => {
    const data = sample();
    const changes: Partial<RasterPairObservation>[] = [
      { config: { theme: "default" } },
      { pngDimensions: { width: 2, height: 1 } },
      { canonicalSourceSha256: hash("other source") },
      { capture: { ...data.pair.capture, theme: "default" } },
    ];
    for (const change of changes)
      expect(() =>
        verifyRasterProductionBinding(
          data.bytes,
          data.trusted,
          [{ ...data.pair, ...change }],
          data.endpoints,
        ),
      ).toThrow();
  });
  for (const name of ["producer", "browser", "runtime"] as const) {
    test(`rejects ${name} physical tool identity drift`, () => {
      const data = sample();
      const endpoints = structuredClone(data.endpoints);
      const endpoint = endpoints.find((row) => row.name === name);
      if (!endpoint) throw new Error("Missing test endpoint");
      endpoint.end.sha256 = hash("different physical file");
      expect(() =>
        verifyRasterProductionBinding(data.bytes, data.trusted, [data.pair], endpoints),
      ).toThrow("Observed producer/tool endpoints mismatch");
    });
  }
  test("rejects incomplete browser identity, DOM endpoint drift and malformed schema even with supplied hash", () => {
    const data = sample();
    for (const mutation of [
      (receipt: JsonObject) => {
        receipt.schema = "legacy";
      },
      (receipt: JsonObject) => {
        receipt.accepted = true;
      },
      (receipt: JsonObject) => {
        receipt.sidecarAutoAccept = true;
      },
    ]) {
      const receipt: JsonObject = JSON.parse(data.bytes.toString());
      mutation(receipt);
      const bytes = Buffer.from(JSON.stringify(receipt));
      expect(() =>
        verifyRasterProductionBinding(
          bytes,
          { ...data.trusted, receiptSha256: rasterSha256(bytes) },
          [data.pair],
          data.endpoints,
        ),
      ).toThrow();
    }
    const incomplete = { ...structuredClone(data.receipt) };
    incomplete.endpoints = incomplete.endpoints.filter((row) => row.kind !== "browser");
    expect(() => createRasterProductionReceipt(incomplete)).toThrow(
      "Incomplete or duplicate producer/tool endpoints",
    );
    const changed = { ...structuredClone(data.receipt) };
    const row = changed.rows[0];
    if (!row) throw new Error("Missing test row");
    row.capture.domSha256After = hash("different DOM");
    expect(() => createRasterProductionReceipt(changed)).toThrow("Capture DOM endpoint drift");
  });
}
