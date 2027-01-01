import { describe, expect, test } from "bun:test";
import { createCatalogStage90ConditionPlan } from "./stage-score-suite";
import { createChromeFontIdentityRequest } from "./visual-state-fidelity";
export function registerChromeFontIdentityRequest(): void {
  describe("Chrome font identity request", () => {
    const font = {
      familyName: "Fixture Sans",
      postScriptName: "FixtureSans-Regular",
      glyphCount: 7,
      isCustomFont: true,
    };
    const resource = {
      url: "file:///fixture/font.woff2",
      bodyPath: "/tmp/font.woff2",
      bytesSha256: "a".repeat(64),
    };

    test("preserves the exact planned condition order and physical resource references", () => {
      const request = createChromeFontIdentityRequest(
        [
          { conditionId: "condition-a", selectedFonts: [font], resourceFiles: [resource] },
          { conditionId: "condition-b", selectedFonts: [font], resourceFiles: [] },
        ],
        ["condition-a", "condition-b"],
      );
      expect(request.schema).toBe("krr-chrome-font-identity-request-v1");
      expect(request.captures).toEqual([
        { conditionId: "condition-a", selectedFonts: [font], resourceFiles: [resource] },
        { conditionId: "condition-b", selectedFonts: [font], resourceFiles: [] },
      ]);
    });

    test("covers the complete stage90 plan in its canonical order", () => {
      const plan = createCatalogStage90ConditionPlan();
      const conditionIds = plan.conditions.map((condition) => condition.conditionId);
      const request = createChromeFontIdentityRequest(
        conditionIds.map((conditionId) => ({
          conditionId,
          selectedFonts: [font],
          resourceFiles: [],
        })),
        conditionIds,
      );
      expect(request.captures).toHaveLength(84);
      expect(request.captures.map((capture) => capture.conditionId)).toEqual(conditionIds);
    });

    test.each([
      ["duplicate conditions", ["condition-a", "condition-a"]],
      ["out-of-order conditions", ["condition-b", "condition-a"]],
      ["missing conditions", ["condition-a"]],
    ])("rejects %s", (_label, expectedIds) => {
      expect(() =>
        createChromeFontIdentityRequest(
          [
            { conditionId: "condition-a", selectedFonts: [font], resourceFiles: [] },
            { conditionId: "condition-b", selectedFonts: [font], resourceFiles: [] },
          ],
          expectedIds,
        ),
      ).toThrow(/condition coverage/);
    });

    test.each([
      ["zero glyphs", { ...font, glyphCount: 0 }],
      ["non-integer glyphs", { ...font, glyphCount: 1.5 }],
      ["missing PostScript name", { ...font, postScriptName: "" }],
    ])("rejects a selected font with %s", (_label, selectedFont) => {
      expect(() =>
        createChromeFontIdentityRequest(
          [{ conditionId: "condition-a", selectedFonts: [selectedFont], resourceFiles: [] }],
          ["condition-a"],
        ),
      ).toThrow(/invalid evidence/);
    });

    test.each([
      ["relative body path", { ...resource, bodyPath: "font.woff2" }],
      ["invalid digest", { ...resource, bytesSha256: "not-a-sha" }],
      ["empty URL", { ...resource, url: "" }],
    ])("rejects a resource with %s", (_label, resourceFile) => {
      expect(() =>
        createChromeFontIdentityRequest(
          [{ conditionId: "condition-a", selectedFonts: [font], resourceFiles: [resourceFile] }],
          ["condition-a"],
        ),
      ).toThrow(/invalid evidence/);
    });
  });
}
