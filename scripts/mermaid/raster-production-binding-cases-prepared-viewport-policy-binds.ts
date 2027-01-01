import { expect, test } from "bun:test";
import { rasterCaptureFixture } from "./raster_binding_test_fixtures";
import {
  createRasterProductionReceipt,
  rasterCaptureContext,
  rasterSha256,
  type TrustedRasterInput,
  verifyRasterProductionBinding,
} from "./raster-production-binding";
import { SVG, sample, WHITE_PNG } from "./raster-production-binding-fixture-sample";
export function registerPreparedViewportPolicyBinds(): void {
  test("prepared viewport policy binds actual viewport to raw capture bounds", () => {
    const capture = rasterCaptureFixture(SVG, "capture DOM");
    capture.viewport = { width: 1724, height: 1863 };
    capture.bounds = { x: 0, y: 0, width: 1724, height: 1863 };
    const config = {
      viewport: { width: 1724, height: 1863, deviceScaleFactor: 1 },
      initialViewport: { width: 1520, height: 845, deviceScaleFactor: 1 },
      theme: "dark",
      referenceMode: "strictVendorOriginal",
      captureResize: "raw-svg-viewbox-viewport-before-assignment-v1",
      sourceFontUrls: [],
      externalImageWaitPolicy: "svg-image-load-decode-positive-dimensions-and-frame-v2",
    };
    expect(rasterCaptureContext(config, capture).viewport).toEqual(capture.viewport);
    expect(() =>
      rasterCaptureContext(config, { ...capture, viewport: { width: 1520, height: 845 } }),
    ).toThrow("Actual raster capture context differs");
    expect(() =>
      rasterCaptureContext(config, {
        ...capture,
        bounds: { ...capture.bounds, width: 1520 },
      }),
    ).toThrow("Prepared viewport differs");
    expect(() => rasterCaptureContext({ ...config, captureResize: "unknown" }, capture)).toThrow(
      "Unsupported strict raster capture policy",
    );
  });
  test("shared capture fixtures keep input-specific DOM hashes and independent nested state", () => {
    const first = rasterCaptureFixture(SVG, "capture DOM");
    const second = rasterCaptureFixture(Buffer.from("different SVG bytes"), "DOM");
    expect(first.domSha256Before).not.toBe(second.domSha256Before);
    expect(first.svg.inputSha256).not.toBe(second.svg.inputSha256);
    first.bounds.width = 2;
    expect(second.bounds.width).toBe(1);
  });
  for (const role of ["official", "candidate"] as const) {
    test(`accepts pinned ${role} synthetic receipt without promoting acceptance`, () => {
      const data = sample(role);
      const verified = verifyRasterProductionBinding(
        data.bytes,
        data.trusted,
        [data.pair],
        data.endpoints,
      );
      expect(verified.accepted).toBe(false);
      expect(verified.diagnosticOnly).toBe(true);
    });
  }
  test("rejects PNG and manifest SHA replacement against original trusted receipt", () => {
    const data = sample();
    const pair = {
      ...data.pair,
      png: WHITE_PNG,
      publishedPng: WHITE_PNG,
      manifest: { ...data.pair.manifest, pngSha256: rasterSha256(WHITE_PNG) },
    };
    expect(() =>
      verifyRasterProductionBinding(data.bytes, data.trusted, [pair], data.endpoints),
    ).toThrow("PNG differs from trusted raster output");
  });
  test("rejects PNG, manifest and sidecar together modified against external pin", () => {
    const data = sample();
    const changed = { ...structuredClone(data.receipt) };
    const row = changed.rows[0];
    if (!row) throw new Error("Missing test row");
    row.pngSha256 = rasterSha256(WHITE_PNG);
    row.publishedPngSha256 = row.pngSha256;
    const pair = {
      ...data.pair,
      png: WHITE_PNG,
      publishedPng: WHITE_PNG,
      manifest: { ...data.pair.manifest, pngSha256: row.pngSha256 },
    };
    expect(() =>
      verifyRasterProductionBinding(
        createRasterProductionReceipt(changed),
        data.trusted,
        [pair],
        data.endpoints,
      ),
    ).toThrow("Trusted raster receipt SHA mismatch");
  });
  test("rejects missing receipt and no externally supplied pin", () => {
    const data = sample();
    expect(() =>
      verifyRasterProductionBinding(Buffer.alloc(0), data.trusted, [data.pair], data.endpoints),
    ).toThrow("Trusted raster receipt SHA mismatch");
    expect(() =>
      verifyRasterProductionBinding(
        data.bytes,
        { ...data.trusted, receiptSha256: "" },
        [data.pair],
        data.endpoints,
      ),
    ).toThrow("Invalid digest");
  });
  for (const field of ["role", "attempt", "nonce"] as const) {
    test(`rejects different trusted ${field} and replay`, () => {
      const data = sample();
      const changed = {
        ...data.trusted,
        [field]: field === "role" ? "candidate" : "different",
      } as TrustedRasterInput;
      if (field === "attempt") changed.attempt = "/fresh/attempt-2";
      expect(() =>
        verifyRasterProductionBinding(data.bytes, changed, [data.pair], data.endpoints),
      ).toThrow("Raster role/attempt/nonce mismatch");
    });
  }
  for (const inventory of [
    [],
    ["class-ja-03", "class-ja-03"],
    ["other"],
    ["class-ja-03", "missing"],
  ]) {
    test(`rejects trusted inventory ${JSON.stringify(inventory)}`, () => {
      const data = sample();
      expect(() =>
        verifyRasterProductionBinding(
          data.bytes,
          { ...data.trusted, inventory },
          [data.pair],
          data.endpoints,
        ),
      ).toThrow();
    });
  }
}
