import { expect, test } from "bun:test";
import fs from "node:fs";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import { assertStrictHtml84ChromeReceipt } from "./stage-score";
import { strictChromeReceiptFixture } from "./stage-score-fixture-strict-chrome-receipt";
export function registerStrictChromeReceiptValidates(): void {
  test("strict Chrome receipt validates optional CoreText path and axis evidence", () => {
    const fixture = strictChromeReceiptFixture();
    try {
      expect(() =>
        assertStrictHtml84ChromeReceipt(
          fixture.receiptPath,
          sha256File(fixture.receiptPath),
          fixture.expected,
        ),
      ).not.toThrow();
      const face = fixture.receipt.fontProvenance[0];
      if (!face?.coreTextDescriptor) throw new Error("missing fixture descriptor");
      face.selectedNodeId = null;
      fs.writeFileSync(fixture.receiptPath, JSON.stringify(fixture.receipt));
      expect(() =>
        assertStrictHtml84ChromeReceipt(
          fixture.receiptPath,
          sha256File(fixture.receiptPath),
          fixture.expected,
        ),
      ).not.toThrow();
      face.scope = "node";
      fs.writeFileSync(fixture.receiptPath, JSON.stringify(fixture.receipt));
      expect(() =>
        assertStrictHtml84ChromeReceipt(
          fixture.receiptPath,
          sha256File(fixture.receiptPath),
          fixture.expected,
        ),
      ).toThrow();
      face.scope = "capture";
      const coordinate = face.coreTextDescriptor.variationCoordinates[0];
      if (!coordinate) throw new Error("missing fixture variation coordinate");
      coordinate.value = 901;
      fs.writeFileSync(fixture.receiptPath, JSON.stringify(fixture.receipt));
      expect(() =>
        assertStrictHtml84ChromeReceipt(
          fixture.receiptPath,
          sha256File(fixture.receiptPath),
          fixture.expected,
        ),
      ).toThrow();
    } finally {
      fs.rmSync(fixture.directory, { recursive: true, force: true });
    }
  });
  test.each(["missing", "loading", "extra"] as const)(
    "strict Chrome receipt rejects font readiness: %s",
    (mode) => {
      const fixture = strictChromeReceiptFixture();
      try {
        expect(() =>
          assertStrictHtml84ChromeReceipt(
            fixture.receiptPath,
            sha256File(fixture.receiptPath),
            fixture.expected,
          ),
        ).not.toThrow();
        const receipt: Record<string, JsonValue> = { ...fixture.receipt };
        if (mode === "missing") delete receipt.fontReadiness;
        if (mode === "loading") receipt.fontReadiness = { status: "loading" };
        if (mode === "extra") receipt.fontReadiness = { status: "loaded", extra: true };
        fs.writeFileSync(fixture.receiptPath, JSON.stringify(receipt));
        expect(() =>
          assertStrictHtml84ChromeReceipt(
            fixture.receiptPath,
            sha256File(fixture.receiptPath),
            fixture.expected,
          ),
        ).toThrow(/font readiness|Chrome fonts are not ready/);
      } finally {
        fs.rmSync(fixture.directory, { recursive: true, force: true });
      }
    },
  );
}
