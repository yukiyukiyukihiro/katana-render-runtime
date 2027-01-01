import path from "node:path";
import type { Response } from "playwright";
import {
  type ChromeObserverFontFace,
  parseChromeObserverFontFaces,
} from "./chromium-observer-font-pins";
import type { JsonValue } from "./dynamic-state";
export const INPUT_STATE_OPERATIONS = [
  "empty",
  "filled",
  "selected",
  "expanded",
  "disabled",
  "focus-visible",
] as const;
export type InputStateOperation = (typeof INPUT_STATE_OPERATIONS)[number];
export const INPUT_STATE_FIXTURE = path.resolve("tests/fixtures/html/aspects/input-state.html");
export const STATE_EXPRESSION =
  "JSON.parse(document.querySelector('#state-summary').textContent || '{}')";
export interface VisualStateSpec {
  caseId: string;
  state: string;
  targetSelector?: string;
  operationKind: string;
  expression: string;
}
export interface ChromeResourceRequest {
  url: string;
  mainDocument: boolean;
  response?: Response;
  finished: boolean;
  failed: boolean;
}
export interface ChromeResourceEntry {
  url: string;
  bodyPath: string;
  bytesSha256: string;
  loaded: true;
}
export interface ChromeSelectedFont {
  familyName: string;
  postScriptName: string;
  glyphCount: number;
  isCustomFont: boolean;
}
export interface ChromeFontIdentityCapture {
  conditionId: string;
  selectedFonts: ChromeSelectedFont[];
  resourceFiles: Array<Pick<ChromeResourceEntry, "url" | "bodyPath" | "bytesSha256">>;
  observerFaces?: ChromeObserverFontFace[];
}
export interface CatalogStage90ResumeOptions {
  observationManifestPath: string;
  finalizedManifestPath: string;
}
export interface CatalogStage90ChromeExecutablePin {
  executablePath: string;
  executableSha256: string;
  fontObserver?: true;
}
export type ResolvedCatalogChromeExecutable = {
  path: string;
  sha256: string;
  fontObserver?: true;
};
export interface ChromeFontIdentityRequest {
  schema: "krr-chrome-font-identity-request-v1";
  captures: ChromeFontIdentityCapture[];
}
export interface ChromeFontObservation {
  selectedFonts: ChromeSelectedFont[];
  unknownReasons: string[];
}
export function createChromeFontIdentityRequest(
  captures: ChromeFontIdentityCapture[],
  expectedConditionIds: readonly string[],
): ChromeFontIdentityRequest {
  const ids = captures.map((capture) => capture.conditionId);
  if (
    ids.length !== expectedConditionIds.length ||
    new Set(ids).size !== ids.length ||
    ids.some((id, index) => id !== expectedConditionIds[index])
  )
    throw new Error("Chrome font identity request condition coverage differs from the plan");
  for (const capture of captures) {
    const observerFaces = parseChromeObserverFontFaces(capture.observerFaces);
    if (
      capture.selectedFonts.some(
        (font) =>
          font.familyName.length === 0 ||
          font.postScriptName.length === 0 ||
          !Number.isSafeInteger(font.glyphCount) ||
          font.glyphCount <= 0,
      ) ||
      capture.resourceFiles.some(
        (resource) =>
          resource.url.length === 0 ||
          !path.isAbsolute(resource.bodyPath) ||
          !/^[a-f0-9]{64}$/.test(resource.bytesSha256),
      ) ||
      observerFaces.some(
        (face) =>
          !capture.selectedFonts.some(
            (font) => !font.isCustomFont && font.postScriptName === face.postScriptName,
          ),
      )
    )
      throw new Error(
        `Chrome font identity request contains invalid evidence: ${capture.conditionId}`,
      );
  }
  return { schema: "krr-chrome-font-identity-request-v1", captures };
}
export function jsonRecord(value: JsonValue | undefined, label: string): Record<string, JsonValue> {
  if (typeof value !== "object" || value === null || Array.isArray(value))
    throw new Error(`${label} is not an object`);
  return value;
}
