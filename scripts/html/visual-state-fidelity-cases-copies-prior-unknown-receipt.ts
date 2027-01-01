import { expect, test } from "bun:test";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { copyCatalogStage90Receipt } from "./visual-state-fidelity";
export function registerCopiesPriorUnknownReceipt(): void {
  test("copies the prior unknown receipt exclusively and rejects tampered bytes", () => {
    const directory = fs.mkdtempSync(path.resolve("tmp/catalog-stage90-resume-test-"));
    try {
      const sourcePath = path.join(directory, "prior-unknown.json");
      const destinationPath = path.join(directory, "fresh-unknown.json");
      const original = Buffer.from('{"status":"unknown"}\n');
      fs.writeFileSync(sourcePath, original);
      const originalSha256 = createHash("sha256").update(original).digest("hex");
      expect(copyCatalogStage90Receipt(sourcePath, destinationPath, originalSha256)).toBe(
        originalSha256,
      );
      expect(fs.readFileSync(destinationPath)).toEqual(original);

      fs.writeFileSync(sourcePath, Buffer.from('{"status":"tampered"}\n'));
      expect(() =>
        copyCatalogStage90Receipt(
          sourcePath,
          path.join(directory, "tampered-copy.json"),
          originalSha256,
        ),
      ).toThrow(/receipt changed/);
      expect(fs.readFileSync(destinationPath)).toEqual(original);
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
}
