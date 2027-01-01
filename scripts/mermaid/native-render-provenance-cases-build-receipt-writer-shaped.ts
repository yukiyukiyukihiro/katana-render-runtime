import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { verifyNativeBuildReceipt } from "./native-build-receipt";
import { createBuildFixture } from "./native-render-provenance-fixture-build";
export function registerBuildReceiptWriterShaped(): void {
  test("native build receipt accepts the writer-shaped artifact without artifact-level success", () => {
    const fixture = createBuildFixture(true);
    try {
      const receipt = JSON.parse(fs.readFileSync(fixture.receiptPath, "utf8")) as {
        compilerArtifact: { success?: boolean };
      };
      expect(receipt.compilerArtifact).not.toHaveProperty("success");
      const verified = verifyNativeBuildReceipt(
        fixture.receiptPath,
        fixture.binaryPath,
        fixture.runtimePath,
        fixture.repository,
      );
      expect(verified.binarySha256).toBe(fixture.binary.sha256);
      expect(verified.sourceFileCount).toBe(5);
      expect(verified.runtimeAssetPins).toEqual([fixture.runtime]);
      const otherBinaryPath = path.join(fixture.root, "bin", "other-krr");
      const otherRuntimePath = path.join(fixture.root, "runtime", "other-mermaid.js");
      fs.writeFileSync(otherBinaryPath, "other binary");
      fs.writeFileSync(otherRuntimePath, "other runtime");
      expect(() =>
        verifyNativeBuildReceipt(
          fixture.receiptPath,
          otherBinaryPath,
          fixture.runtimePath,
          fixture.repository,
        ),
      ).toThrow("Native build receipt points to a different CLI binary");
      expect(() =>
        verifyNativeBuildReceipt(
          fixture.receiptPath,
          fixture.binaryPath,
          otherRuntimePath,
          fixture.repository,
        ),
      ).toThrow("Native build receipt does not pin the selected Mermaid runtime");
    } finally {
      fs.rmSync(fixture.root, { recursive: true, force: true });
    }
  });
  test("legacy v1 keeps ordinary duplicate-key JSON behavior", () => {
    const fixture = createBuildFixture(true);
    try {
      const raw = fs.readFileSync(fixture.receiptPath, "utf8");
      fs.writeFileSync(
        fixture.receiptPath,
        `{"schema":"krr-native-build-receipt-v1",${raw.slice(1)}`,
      );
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
  test("native Cargo artifact receipt accepts fresh false as a valid cache-hit result", () => {
    const fixture = createBuildFixture(false);
    try {
      const verified = verifyNativeBuildReceipt(
        fixture.receiptPath,
        fixture.binaryPath,
        fixture.runtimePath,
        fixture.repository,
      );
      expect(verified.binarySha256).toBe(fixture.binary.sha256);
    } finally {
      fs.rmSync(fixture.root, { recursive: true, force: true });
    }
  });
  test("native build receipt rejects a nonboolean Cargo freshness claim", () => {
    const fixture = createBuildFixture(true);
    try {
      const receipt = JSON.parse(fs.readFileSync(fixture.receiptPath, "utf8")) as {
        compilerArtifact: { artifact: { fresh: boolean | string } };
      };
      receipt.compilerArtifact.artifact.fresh = "fresh";
      fs.writeFileSync(fixture.receiptPath, JSON.stringify(receipt));
      expect(() =>
        verifyNativeBuildReceipt(
          fixture.receiptPath,
          fixture.binaryPath,
          fixture.runtimePath,
          fixture.repository,
        ),
      ).toThrow("Cargo artifact proof is missing a successful matching artifact event");
    } finally {
      fs.rmSync(fixture.root, { recursive: true, force: true });
    }
  });
  test("native build receipt rejects a metadata observation outside the writer probe label", () => {
    const fixture = createBuildFixture(true, "cargo-metadata");
    try {
      expect(() =>
        verifyNativeBuildReceipt(
          fixture.receiptPath,
          fixture.binaryPath,
          fixture.runtimePath,
          fixture.repository,
        ),
      ).toThrow("Cargo metadata process label does not match the writer probe convention");
    } finally {
      fs.rmSync(fixture.root, { recursive: true, force: true });
    }
  });
}
