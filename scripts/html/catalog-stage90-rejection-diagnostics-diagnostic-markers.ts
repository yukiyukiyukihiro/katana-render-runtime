import type { JsonValue } from "./dynamic-state";
export const CAPTURE_EXCEPTION = "capture-exception";
export const MISSING_KRR_CAPTURE = "missing-krr-capture";
export const RESOURCE_OR_CDP_PROBLEM = "resource-or-cdp-problem";
export const REJECTED_OBSERVER = "rejected-observer";
export const KRR_CHROME_MISMATCH = "krr-chrome-mismatch";
export const GENERIC_VERIFICATION_REJECTION = "generic-verification-rejection";
export const OBSERVER_REJECTION_REASONS = new Set([
  "Chromium font observation physical pin differs",
  "Chromium font observation condition binding differs",
  "Chromium font observation process executable differs",
  "Chromium font observation process arguments differ",
  "font observer event has no args object",
  "font observer event schema mismatch",
  "font observer event process binding mismatch",
  "used strike has no joined scaler",
  "used strike has incomplete retained paint",
  "invalid trace contract",
  "trace SHA256 mismatch",
  "no joined retained-paint font instance",
]);
export const KRR_CHROME_MISMATCH_REASONS = new Set([
  "CoreText PostScript names differ from the ordered selected-font request",
  "font identity response differs from the strict Chrome receipt",
  "Chrome and KRR state differ after font provenance resolution",
  "matching physical font has no observed layout run",
  "Chromium font instance is incomplete or invalid",
  "applied design coordinates differ",
  "Chrome and KRR font instance sets differ",
  "selected physical font set is empty",
  "variable font instance identity is not established",
  "physical font file and face identities differ",
  "physical font provenance is incomplete or invalid",
]);
export type FixedReasonCategory =
  | typeof CAPTURE_EXCEPTION
  | typeof MISSING_KRR_CAPTURE
  | typeof RESOURCE_OR_CDP_PROBLEM
  | typeof REJECTED_OBSERVER
  | typeof KRR_CHROME_MISMATCH
  | typeof GENERIC_VERIFICATION_REJECTION;
export type JsonRecord = Record<string, JsonValue>;
export const DIAGNOSTIC_MARKERS = [
  ["used strike has no joined scaler", "observer-strike-missing-scaler"],
  ["used strike has incomplete retained paint", "observer-incomplete-retained-paint"],
  ["no joined retained-paint font instance", "observer-no-font-instance"],
  ["font observer event schema mismatch", "observer-event-schema"],
  ["font observer event process binding mismatch", "observer-event-process-binding"],
  ["observer Chrome evidence validation failed:", "observer-evidence-validation"],
  ["page.goto:", "chrome-navigation"],
  ["page.screenshot:", "chrome-screenshot"],
  ["page.evaluate:", "chrome-page-evaluation"],
  ["locator.click:", "chrome-click"],
  ["observer Chrome capture failed:", "observer-capture"],
  ["test result: FAILED.", "krr-native-test-failed"],
  ["Catalog target geometry is missing:", "krr-target-geometry"],
  ["Operation evidence does not prove", "krr-operation-evidence"],
  ["actual font audit is incomplete", "krr-font-audit-incomplete"],
  [
    "Chrome retained font observation face index is invalid",
    "font-probe-observer-invalid-face-index",
  ],
  [
    "Chrome retained font observation has no unique matching face",
    "font-probe-observer-no-unique-face",
  ],
  [
    "Chrome retained font observation path is not canonical",
    "font-probe-observer-file-unavailable",
  ],
  ["Chrome retained font observation file is unavailable", "font-probe-observer-file-unavailable"],
  ["Chrome retained font observation physical file differs", "font-probe-observer-file-differs"],
  [
    "Chrome retained font observation file is not a usable font",
    "font-probe-observer-invalid-font",
  ],
  [
    "Chrome retained font observation face does not match the selected font",
    "font-probe-observer-face-mismatch",
  ],
  ["Chrome retained font observation physical face is invalid", "font-probe-observer-invalid-face"],
  ["Chrome retained font observation physical face differs", "font-probe-observer-face-mismatch"],
  [
    "Chrome retained font observation changed before verification",
    "font-probe-observer-file-differs",
  ],
  ["no exact physical face matched the CDP PostScript name", "font-probe-no-physical-face"],
  ["multiple physical file/face-index matches are ambiguous", "font-probe-ambiguous-physical-face"],
  ["font face is memory-only, not physically attributable", "font-probe-memory-only-face"],
  [
    "selected family has no uniquely indexed physical font file",
    "font-probe-unindexed-system-font",
  ],
  ["selected family has ambiguous physical face indices", "font-probe-ambiguous-face-index"],
  ["shared font bytes differ from the physical file", "font-probe-font-bytes-differ"],
  ["fontdb face bytes differ from the physical file", "font-probe-font-bytes-differ"],
  ["font file changed while hashing", "font-probe-font-bytes-differ"],
  ["font source is not a regular file", "font-probe-not-regular-file"],
  ["canonicalize font:", "font-probe-file-unavailable"],
  ["read font:", "font-probe-file-unavailable"],
  ["stat font:", "font-probe-file-unavailable"],
  ["no exact URL-bound CoreText descriptor matched", "font-probe-no-coretext-match"],
  ["multiple URL-bound CoreText physical face matches", "font-probe-ambiguous-coretext-face"],
  ["CoreText URL descriptors expose no collection index", "font-probe-collection-index"],
  ["CoreText URL descriptors cannot prove nonzero face index", "font-probe-collection-index"],
  [
    "CoreText URL descriptors cannot prove a nonzero collection face index",
    "font-probe-collection-index",
  ],
  ["Chrome and KRR state differ after font provenance resolution", "chrome-krr-state-mismatch"],
  ["physical font file and face identities differ", "chrome-krr-face-mismatch"],
  ["Chrome and KRR font instance sets differ", "chrome-krr-instance-mismatch"],
  ["applied design coordinates differ", "chrome-krr-design-coordinate-mismatch"],
] as const;
