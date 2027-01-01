import { expect, setDefaultTimeout, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { type JsonValue, sha256 } from "./mermaid-pair-manifest";
import {
  canonicalRegularFile,
  digestFileRecords,
  sameFileRecords,
  verifyNativeBuildReceipt,
} from "./native-build-receipt";
import { managedBuildSchemaName } from "./native-cli-managed-build-schema";
import { parseNativeRenderOptions } from "./native-render-provenance";
import { createBuildFixture } from "./native-render-provenance-fixture-build";
import { nativeRenderOptionArgs } from "./native-render-provenance-fixture-option-args";
export function registerReceiptHelpersEnforceCanonical(): void {
  // 実Gitと物理ファイルを使う証跡検証は、負荷が高い時に約15秒かかった。
  setDefaultTimeout(30_000);
  test.each([
    ["0", "--render-concurrency must be 1 or 2"],
    ["3", "--render-concurrency must be 1 or 2"],
    ["abc", "--render-concurrency must be 1 or 2"],
  ] as const)("native render options reject concurrency %s", (value, expected) => {
    expect(() =>
      parseNativeRenderOptions(nativeRenderOptionArgs.concat("--render-concurrency", value)),
    ).toThrow(expected);
  });
  test("native render options reject a missing concurrency value", () => {
    expect(() =>
      parseNativeRenderOptions(nativeRenderOptionArgs.concat("--render-concurrency")),
    ).toThrow("--render-concurrency must be 1 or 2");
  });
  test("native render options reject duplicate concurrency parameters", () => {
    expect(() =>
      parseNativeRenderOptions(
        nativeRenderOptionArgs.concat("--render-concurrency", "1", "--render-concurrency", "2"),
      ),
    ).toThrow("--render-concurrency must be specified at most once");
  });
  test("native source manifest digest binds sorted path, hash, and size records", () => {
    const records = [
      { path: "/repo/A.rs", sha256: "a".repeat(64), size: 12 },
      { path: "/repo/b.rs", sha256: "b".repeat(64), size: 34 },
    ];
    const material = records
      .map((record) => `${record.path}\0${record.sha256}\0${record.size}\n`)
      .join("");
    expect(digestFileRecords(records)).toBe(sha256(Buffer.from(material, "utf8")));
  });
  test("native receipt helpers enforce canonical files and ordered file records", () => {
    const root = fs.mkdtempSync(path.join(os.tmpdir(), "native-receipt-helpers-"));
    try {
      const canonicalRoot = fs.realpathSync(root);
      const regularFile = path.join(canonicalRoot, "source.rs");
      const symbolicLink = path.join(canonicalRoot, "source-link.rs");
      fs.writeFileSync(regularFile, "source");
      fs.symlinkSync(regularFile, symbolicLink);
      expect(canonicalRegularFile(regularFile, "source")).toBe(regularFile);
      expect(() => canonicalRegularFile(symbolicLink, "source")).toThrow(
        "source is not a canonical regular file",
      );
      expect(() => canonicalRegularFile(canonicalRoot, "source")).toThrow(
        "source is not a canonical regular file",
      );
      expect(() => canonicalRegularFile("source.rs", "source")).toThrow(
        "source path is not absolute and canonical",
      );

      const first = { path: "/repo/a.rs", sha256: "a".repeat(64), size: 12 };
      const second = { path: "/repo/b.rs", sha256: "b".repeat(64), size: 34 };
      const recordCases = [
        { left: [first, second], right: [first, second], expected: true },
        { left: [first, second], right: [second, first], expected: false },
        { left: [first], right: [first, second], expected: false },
        { left: [first], right: [{ ...first, path: "/repo/other.rs" }], expected: false },
        { left: [first], right: [{ ...first, sha256: "c".repeat(64) }], expected: false },
        { left: [first], right: [{ ...first, size: 13 }], expected: false },
      ];
      for (const { left, right, expected } of recordCases) {
        expect(sameFileRecords(left, right)).toBe(expected);
      }
    } finally {
      fs.rmSync(root, { recursive: true, force: true });
    }
  });
  test("managed native schema cannot fall back to a valid legacy v1 receipt", () => {
    const fixture = createBuildFixture(true);
    try {
      const original = fs.readFileSync(fixture.receiptPath, "utf8");
      const receipt = JSON.parse(original) as { [key: string]: JsonValue };
      receipt.schema = managedBuildSchemaName;
      fs.writeFileSync(fixture.receiptPath, JSON.stringify(receipt));
      expect(() =>
        verifyNativeBuildReceipt(
          fixture.receiptPath,
          fixture.binaryPath,
          fixture.runtimePath,
          fixture.repository,
        ),
      ).toThrow(/expected|Invalid/);
      fs.writeFileSync(fixture.receiptPath, original);
      expect(
        verifyNativeBuildReceipt(
          fixture.receiptPath,
          fixture.binaryPath,
          fixture.runtimePath,
          fixture.repository,
        ).binarySha256,
      ).toBe(fixture.binary.sha256);
    } finally {
      fs.rmSync(fixture.root, { recursive: true, force: true });
    }
  });
}
