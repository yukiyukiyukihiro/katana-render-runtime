import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { fileSha256 } from "./mermaid-pair-manifest";
import {
  assertNativeFrameFontContext,
  readNativeFrameFontContext,
} from "./native-frame-capture-context";
import type { NativeFrameEvidence } from "./native-frame-evidence";
import {
  NATIVE_FRAME_TARGETS,
  nativeFrameCaptureWrapper,
  verifyNativeFrameEvidence,
} from "./native-frame-evidence";
import {
  fixture,
  nativeFrameConfigDefaults,
  rewritePin,
  validFontContext,
} from "./native-frame-evidence-fixture-valid-font-context";
export function registerBindsConfigValuesCacheable(): void {
  test("preserves no-viewBox fallback and rejects malformed natural dimensions", () => {
    const fallback = nativeFrameCaptureWrapper('<svg id="unit"/>', { width: 10, height: 8 });
    expect(fallback).toContain('<div id="diagram"><svg id="unit"/></div>');
    for (const viewBox of ["0 0 20", "0 0 0 20", "0 0 -1 20", "0 0 NaN 20"]) {
      expect(() =>
        nativeFrameCaptureWrapper(
          `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${viewBox}"/>`,
          {
            width: 44,
            height: 44,
          },
        ),
      ).toThrow("invalid SVG viewBox");
    }
  });
  test("requires the exact C4 and TreeView target inventory and physical pins", () => {
    const data = fixture();
    try {
      expect(verifyNativeFrameEvidence(data.value, "en").rows).toHaveLength(8);
    } finally {
      fs.rmSync(data.root, { recursive: true, force: true });
    }
  });
  test("verifies the Japanese target inventory", () => {
    const data = fixture("ja");
    try {
      expect(verifyNativeFrameEvidence(data.value, "ja").rows).toHaveLength(8);
    } finally {
      fs.rmSync(data.root, { recursive: true, force: true });
    }
  });
  test("accepts full fixture evidence and rejects the old geometry-only sidecar", () => {
    const expected = [...NATIVE_FRAME_TARGETS, "native-extra-1"],
      complete = fixture("en", expected),
      geometryOnly = fixture();
    try {
      expect(verifyNativeFrameEvidence(complete.value, "en", expected).rows).toHaveLength(9);
      expect(() => verifyNativeFrameEvidence(complete.value, "en", expected.slice(0, -1))).toThrow(
        "Native frame inventory differs",
      );
      expect(() =>
        verifyNativeFrameEvidence(complete.value, "en", [...expected, expected[0] as string]),
      ).toThrow("Native frame inventory");
      expect(() => verifyNativeFrameEvidence(geometryOnly.value, "en", expected)).toThrow(
        "Native frame inventory differs",
      );
    } finally {
      fs.rmSync(complete.root, { recursive: true, force: true });
      fs.rmSync(geometryOnly.root, { recursive: true, force: true });
    }
  });
  test("rejects duplicate or missing target rows", () => {
    const data = fixture();
    try {
      const changed: NativeFrameEvidence = {
        ...data.value,
        rows: data.value.rows.slice(),
      };
      const duplicate = changed.rows[0];
      if (duplicate === undefined) throw new Error("missing native frame fixture");
      changed.rows.pop();
      changed.rows.push({ ...duplicate });
      expect(() => verifyNativeFrameEvidence(changed, "en")).toThrow(
        "Native frame inventory differs",
      );
    } finally {
      fs.rmSync(data.root, { recursive: true, force: true });
    }
  });
  test("binds config, frame values, and cacheable font context", () => {
    const data = fixture();
    try {
      const font = readNativeFrameFontContext(data.value.fontContext);
      expect(() => assertNativeFrameFontContext(data.value.fontContext, font)).not.toThrow();
      expect(() =>
        assertNativeFrameFontContext(data.value.fontContext, { ...font, platform: "other" }),
      ).toThrow("Native frame font context differs");
      const row = data.value.rows[0];
      if (row === undefined) throw new Error("missing native frame fixture");
      const changedRows: NativeFrameEvidence = {
        ...data.value,
        rows: [{ ...row, frame: { ...row.frame, scale: 2 } }, ...data.value.rows.slice(1)],
      };
      expect(() => verifyNativeFrameEvidence(changedRows, "en")).toThrow("pinned capture config");
      fs.writeFileSync(data.value.config.path, "config");
      data.value.config.sha256 = fileSha256(data.value.config.path);
      expect(() => verifyNativeFrameEvidence(data.value, "en")).toThrow();
      rewritePin(data.value.config, { ...nativeFrameConfigDefaults(), theme: "light" });
      expect(() => verifyNativeFrameEvidence(data.value, "en")).toThrow();
      rewritePin(data.value.config, nativeFrameConfigDefaults());
      rewritePin(data.value.fontContext, {
        ...validFontContext(),
        cacheable: false,
        recordCount: 0,
        missReasons: ["unavailable"],
      });
      expect(() => verifyNativeFrameEvidence(data.value, "en")).toThrow();
    } finally {
      fs.rmSync(data.root, { recursive: true, force: true });
    }
  });
  test("rejects a changed PNG or probe binding", () => {
    const data = fixture();
    try {
      const changed: NativeFrameEvidence = {
        ...data.value,
        rows: data.value.rows.map((row) => ({ ...row })),
      };
      const first = changed.rows[0];
      if (first === undefined) throw new Error("missing native frame fixture");
      fs.writeFileSync(first.png.path, "tampered", { flag: "w" });
      expect(() => verifyNativeFrameEvidence(changed, "en")).toThrow("native PNG changed");
      const bindingData = fixture();
      const bindingChanged: NativeFrameEvidence = {
        ...bindingData.value,
        rows: bindingData.value.rows.map((row) => ({ ...row, argv: [...row.argv] })),
      };
      const bindingRow = bindingChanged.rows[0];
      if (bindingRow === undefined) throw new Error("missing native frame binding fixture");
      bindingRow.argv[0] = path.join(bindingData.root, "other-probe");
      expect(() => verifyNativeFrameEvidence(bindingChanged, "en")).toThrow(
        "Native frame probe binding differs",
      );
      fs.rmSync(bindingData.root, { recursive: true, force: true });
    } finally {
      fs.rmSync(data.root, { recursive: true, force: true });
    }
  });
}
