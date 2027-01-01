import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { digestStringRecord, verifyNativeBuildReceipt } from "./native-build-receipt";
import { createBuildFixture } from "./native-render-provenance-fixture-build";
export function registerBuildReceiptReapedProxy(): void {
  test("native build receipt rejects mismatched environment and owned process evidence", () => {
    const fixture = createBuildFixture();
    try {
      const receipt = JSON.parse(fs.readFileSync(fixture.receiptPath, "utf8")) as {
        build: { environment: { [key: string]: string }; environmentSha256: string; pid: number };
      };
      receipt.build.environmentSha256 = "0".repeat(64);
      fs.writeFileSync(fixture.receiptPath, JSON.stringify(receipt));
      expect(() =>
        verifyNativeBuildReceipt(
          fixture.receiptPath,
          fixture.binaryPath,
          fixture.runtimePath,
          fixture.repository,
        ),
      ).toThrow("Native build environment digest is invalid");
      receipt.build.environmentSha256 = digestStringRecord(receipt.build.environment);
      receipt.build.pid = 0;
      fs.writeFileSync(fixture.receiptPath, JSON.stringify(receipt));
      expect(() =>
        verifyNativeBuildReceipt(
          fixture.receiptPath,
          fixture.binaryPath,
          fixture.runtimePath,
          fixture.repository,
        ),
      ).toThrow("Native build receipt does not contain a successful owned build");
    } finally {
      fs.rmSync(fixture.root, { recursive: true, force: true });
    }
  });
  test("native build receipt requires a reaped proxy-owned krr-build child", () => {
    const fixture = createBuildFixture();
    try {
      const receipt = JSON.parse(fs.readFileSync(fixture.receiptPath, "utf8")) as {
        build: { argv: string[]; errors: string[]; reaped: boolean };
      };
      receipt.build.reaped = false;
      fs.writeFileSync(fixture.receiptPath, JSON.stringify(receipt));
      expect(() =>
        verifyNativeBuildReceipt(
          fixture.receiptPath,
          fixture.binaryPath,
          fixture.runtimePath,
          fixture.repository,
        ),
      ).toThrow("Native build receipt does not contain a successful owned build");

      receipt.build.reaped = true;
      receipt.build.argv[1] = "shell";
      fs.writeFileSync(fixture.receiptPath, JSON.stringify(receipt));
      expect(() =>
        verifyNativeBuildReceipt(
          fixture.receiptPath,
          fixture.binaryPath,
          fixture.runtimePath,
          fixture.repository,
        ),
      ).toThrow("Native build receipt does not identify the owned krr-build target");
    } finally {
      fs.rmSync(fixture.root, { recursive: true, force: true });
    }
  });
  test("native build receipt binds normalized guard to the owned stderr trace", () => {
    const fixture = createBuildFixture();
    try {
      const receipt = JSON.parse(fs.readFileSync(fixture.receiptPath, "utf8")) as {
        binaryProvenance: { rawGuard: { current_bytes: number } };
      };
      receipt.binaryProvenance.rawGuard.current_bytes = 2048;
      fs.writeFileSync(fixture.receiptPath, JSON.stringify(receipt));
      expect(() =>
        verifyNativeBuildReceipt(
          fixture.receiptPath,
          fixture.binaryPath,
          fixture.runtimePath,
          fixture.repository,
        ),
      ).toThrow("Raw binary guard report differs from the owned build logs");
    } finally {
      fs.rmSync(fixture.root, { recursive: true, force: true });
    }
  });
  test("native build receipt rejects changed source bytes", () => {
    const fixture = createBuildFixture();
    try {
      fs.appendFileSync(path.join(fixture.repository, "src/main.rs"), "changed\n");
      expect(() =>
        verifyNativeBuildReceipt(
          fixture.receiptPath,
          fixture.binaryPath,
          fixture.runtimePath,
          fixture.repository,
        ),
      ).toThrow("changed after its receipt was written");
    } finally {
      fs.rmSync(fixture.root, { recursive: true, force: true });
    }
  });
}
