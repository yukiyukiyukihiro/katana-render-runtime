import { expect, test } from "bun:test";
import fs from "node:fs";
import { type FileRecord, verifyNativeBuildReceipt } from "./native-build-receipt";
import { createBuildFixture } from "./native-render-provenance-fixture-build";
export function registerBuildReceiptOverCapacity(): void {
  test("native build receipt rejects over-capacity while allowing an attested cache hit", () => {
    const fixture = createBuildFixture();
    try {
      type Identity = FileRecord & {
        device: number;
        inode: number;
        mtimeNs: string;
        ctimeNs: string;
      };
      const receipt = JSON.parse(fs.readFileSync(fixture.receiptPath, "utf8")) as {
        capacityPreflight: { current_bytes: number };
        binaryProvenance: { binaryBefore: Identity | null; binaryAfter: Identity };
      };
      receipt.capacityPreflight.current_bytes = 16106127361;
      fs.writeFileSync(fixture.receiptPath, JSON.stringify(receipt));
      expect(() =>
        verifyNativeBuildReceipt(
          fixture.receiptPath,
          fixture.binaryPath,
          fixture.runtimePath,
          fixture.repository,
        ),
      ).toThrow("capacity preflight does not prove an under-threshold repository target");

      receipt.capacityPreflight.current_bytes = 1024;
      receipt.binaryProvenance.binaryBefore = { ...receipt.binaryProvenance.binaryAfter };
      fs.writeFileSync(fixture.receiptPath, JSON.stringify(receipt));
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
