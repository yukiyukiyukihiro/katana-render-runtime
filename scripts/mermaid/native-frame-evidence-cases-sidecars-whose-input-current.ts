import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { makeOnePixelPng } from "./mermaid_pair_test_support";
import { fileSha256 } from "./mermaid-pair-manifest";
import {
  NATIVE_FRAME_TARGETS,
  parseNativeFrameEvidence,
  scoreNativeFramePaintProjection,
  verifyNativeFrameEvidence,
} from "./native-frame-evidence";
import { fixture } from "./native-frame-evidence-fixture-valid-font-context";
import { MagickOps } from "./reference_image_ops";
export function registerSidecarsWhoseInputCurrent(): void {
  test("rejects a truncated PNG after the physical decoder check", () => {
    const data = fixture();
    try {
      const first = data.value.rows[0];
      if (first === undefined) throw new Error("missing native frame fixture");
      fs.writeFileSync(first.png.path, makeOnePixelPng().subarray(0, 24), { flag: "w" });
      first.png.sha256 = fileSha256(first.png.path);
      expect(() => verifyNativeFrameEvidence(data.value, "en")).toThrow("Command failed");
    } finally {
      fs.rmSync(data.root, { recursive: true, force: true });
    }
  });
  test("rejects probe output with a mismatched wrapper source SHA", () => {
    const data = fixture();
    try {
      const first = data.value.rows[0];
      if (first === undefined) throw new Error("missing native frame fixture");
      fs.writeFileSync(first.stdout.path, `${"source_sha256="}${"0".repeat(64)}\n`, {
        flag: "w",
      });
      first.stdout.sha256 = fileSha256(first.stdout.path);
      expect(() => verifyNativeFrameEvidence(data.value, "en")).toThrow("HTML input SHA changed");
    } finally {
      fs.rmSync(data.root, { recursive: true, force: true });
    }
  });
  test("parses only the native sidecar schema", () => {
    const data = fixture();
    try {
      expect(parseNativeFrameEvidence(data.value).schema).toBe(
        "krr-mermaid-native-frame-evidence-v1",
      );
      expect(() => parseNativeFrameEvidence({ ...data.value, accepted: true })).toThrow();
    } finally {
      fs.rmSync(data.root, { recursive: true, force: true });
    }
  });
  test("rejects sidecars whose input is not the current candidate pair", async () => {
    const data = fixture();
    try {
      const rows = new Map(data.value.rows.map((row) => [row.slug, row]));
      const pairs = NATIVE_FRAME_TARGETS.map((slug) => {
        const row = rows.get(slug);
        if (row === undefined) throw new Error(`missing fixture row: ${slug}`);
        return {
          slug,
          officialPath: row.sourcePng.path,
          katanaPath: row.sourcePng.path,
          officialSvgPath: row.inputSvg.path,
          katanaSvgPath: row.inputSvg.path,
        };
      });
      const first = pairs[0];
      if (first === undefined) throw new Error("missing native frame fixture");
      first.katanaSvgPath = pairs[1]?.katanaSvgPath ?? first.katanaSvgPath;
      await expect(
        scoreNativeFramePaintProjection(
          pairs,
          data.value,
          path.join(data.root, "comparison"),
          "dark",
          new MagickOps(path.join(data.root, "magick"), null, "dark"),
        ),
      ).rejects.toThrow("Native frame input SVG is not the current candidate");
    } finally {
      fs.rmSync(data.root, { recursive: true, force: true });
    }
  });
}
