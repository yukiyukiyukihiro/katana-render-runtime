import { describe, expect, test } from "bun:test";
import { catalogStage90RejectionDiagnostics } from "./catalog-stage90-rejection-diagnostics";
export function registerCatalogStage90RejectionDiagnostics(): void {
  describe("catalog stage90 rejection diagnostics", () => {
    const completeRow = {
      status: "unverified",
      krrReportPath: "/private/krr.json",
      krrReportSha256: "a".repeat(64),
      krrCapturePath: "/private/krr.png",
      krrCaptureSha256: "b".repeat(64),
      fontIdentityObservation: { status: "observed", unknownReasons: [] },
      resourceProvenance: { inventoryComplete: true },
    };

    test("emits only canonical unverified condition IDs with fixed categories", () => {
      expect(
        catalogStage90RejectionDiagnostics(
          ["canonical-capture", "canonical-font", "canonical-captured"],
          [
            { ...completeRow, error: "secret path /private/error" },
            {
              ...completeRow,
              unknownReason: "Error: physical font file and face identities differ",
            },
            { ...completeRow, status: "captured" },
          ],
        ),
      ).toEqual({
        schema: "krr-html84-stage90-rejection-diagnostics-v2",
        conditions: [
          { conditionId: "canonical-capture", category: "capture-exception" },
          {
            conditionId: "canonical-font",
            category: "krr-chrome-mismatch",
            detail: "chrome-krr-face-mismatch",
          },
        ],
      });
    });

    test("classifies capture boundaries and redacts arbitrary rejection text", () => {
      const diagnostics = catalogStage90RejectionDiagnostics(
        ["missing-krr", "resource", "observer", "fallback"],
        [
          {
            status: "unverified",
            krrReportPath: "/private/krr.json",
            krrReportSha256: "a".repeat(64),
          },
          {
            ...completeRow,
            fontIdentityObservation: {
              status: "unknown",
              unknownReasons: ["sensitive CDP detail"],
            },
            resourceProvenance: { inventoryComplete: false },
          },
          {
            ...completeRow,
            unknownReason: "Error: trace SHA256 mismatch",
          },
          {
            ...completeRow,
            unknownReason: "malicious /private/path with coordinates 12,34",
          },
        ],
      );
      expect(diagnostics.conditions.map((condition) => condition.category)).toEqual([
        "missing-krr-capture",
        "resource-or-cdp-problem",
        "rejected-observer",
        "generic-verification-rejection",
      ]);
      expect(JSON.stringify(diagnostics)).not.toContain("sensitive CDP detail");
      expect(JSON.stringify(diagnostics)).not.toContain("/private/path");
    });

    test("identifies an observer failure and a font-probe failure using fixed details", () => {
      const diagnostics = catalogStage90RejectionDiagnostics(
        ["visual", "events"],
        [
          {
            error:
              "ObserverBrowserFailure: observer Chrome evidence validation failed: Error: used strike has no joined scaler: observer-scaler-file-uri-needs-normalization\n/private/trace.json",
          },
          {
            ...completeRow,
            fontIdentityUnknownReasons: [
              "private-name: no exact physical face matched the CDP PostScript name",
            ],
          },
        ],
      );
      expect(diagnostics.conditions).toEqual([
        {
          conditionId: "visual",
          category: "capture-exception",
          detail: "observer-scaler-file-uri-needs-normalization",
        },
        {
          conditionId: "events",
          category: "generic-verification-rejection",
          detail: "font-probe-no-physical-face",
        },
      ]);
    });

    test("reports only allowlisted stages of font reconciliation", () => {
      const diagnostics = catalogStage90RejectionDiagnostics(
        [
          "observed-stage",
          "untrusted-stage",
          "ambiguous-font",
          "inaccessible-font",
          "no-observer-font",
        ],
        [
          { ...completeRow, fontIdentityFailureStage: "font-reconciliation-krr-receipt" },
          { ...completeRow, fontIdentityFailureStage: "/private/evidence.json" },
          {
            ...completeRow,
            fontIdentityUnknownReasons: [
              "private font: multiple physical file/face-index matches are ambiguous",
            ],
          },
          {
            ...completeRow,
            fontIdentityUnknownReasons: ["private font: read font: /private/font.ttc"],
          },
          {
            ...completeRow,
            fontIdentityUnknownReasons: [
              "private font: selected family has no uniquely indexed physical font file; Chrome retained font observation has no unique matching face",
            ],
          },
        ],
      );
      expect(diagnostics.conditions.map((condition) => condition.detail)).toEqual([
        "font-reconciliation-krr-receipt",
        undefined,
        "font-probe-ambiguous-physical-face",
        "font-probe-file-unavailable",
        "font-probe-observer-no-unique-face",
      ]);
      expect(JSON.stringify(diagnostics)).not.toContain("/private/");
    });
  });
}
