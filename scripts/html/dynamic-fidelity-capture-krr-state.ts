import { randomUUID } from "node:crypto";
import fs from "node:fs";
import type { JsonValue } from "./dynamic-state";
import { assertExpectedInputSha, sha256File } from "./reference-capture";
export type DynamicViewport = { width: number; height: number };
export const DYNAMIC_VIEWPORTS = [
  { width: 1280, height: 900 },
  { width: 960, height: 720 },
  { width: 620, height: 900 },
] as const;
export async function captureDynamicStatePair(
  fixture: string,
  captureChrome: () => Promise<JsonValue>,
  captureKrr: (sourceSha256: string) => JsonValue,
): Promise<{ sourceSha256: string; chromeState: JsonValue; krrState: JsonValue }> {
  const sourceSha256 = sha256File(fixture);
  const chromeState = await captureChrome();
  assertExpectedInputSha(sourceSha256, sha256File(fixture));
  const krrState = captureKrr(sourceSha256);
  assertExpectedInputSha(sourceSha256, sha256File(fixture));
  return { sourceSha256, chromeState, krrState };
}
export function captureKrrState(
  binary: string,
  fixture: string,
  expression: string,
  output: string,
  caseId = "dynamic-dom",
  viewport: DynamicViewport = DYNAMIC_VIEWPORTS[0],
  expectedHtmlSha256?: string,
): JsonValue {
  const sourceSha256 = sha256File(fixture);
  assertExpectedInputSha(expectedHtmlSha256, sourceSha256);
  const binarySha256 = sha256File(binary);
  const nonce = randomUUID();
  const result = Bun.spawnSync(
    [binary, "writes_fixture_feature_state_interactive", "--nocapture"],
    {
      env: {
        ...process.env,
        KRR_HTML_FEATURE_INPUT: fixture,
        KRR_HTML_FEATURE_EXPRESSION: expression,
        KRR_HTML_FEATURE_NONCE: nonce,
        KRR_HTML_FEATURE_CASE: caseId,
        KRR_HTML_FEATURE_BINARY_SHA256: binarySha256,
        KRR_HTML_FEATURE_WIDTH: String(viewport.width),
        KRR_HTML_FEATURE_HEIGHT: String(viewport.height),
        KRR_HTML_FEATURE_OUTPUT: output,
      },
    },
  );
  if (result.exitCode !== 0)
    throw new Error(
      new TextDecoder().decode(result.stdout) + new TextDecoder().decode(result.stderr),
    );
  if (sha256File(binary) !== binarySha256) throw new Error("Dynamic probe binary changed");
  assertExpectedInputSha(sourceSha256, sha256File(fixture));
  if (!new TextDecoder().decode(result.stdout).includes("test result: ok. 1 passed"))
    throw new Error("Dynamic diagnostic did not execute exactly one test");
  return readKrrDynamicState(output, nonce, sourceSha256, binarySha256);
}
export function readKrrDynamicState(
  output: string,
  nonce: string,
  sourceSha256: string,
  binarySha256: string,
): JsonValue {
  const report: JsonValue = JSON.parse(fs.readFileSync(output, "utf8"));
  if (typeof report !== "object" || report === null) throw new Error("Invalid dynamic report");
  const value = report as Record<string, JsonValue>;
  if (value.executionNonce !== nonce || value.htmlSha256 !== sourceSha256)
    throw new Error("Stale dynamic report");
  if (value.state === undefined) throw new Error("Missing dynamic state");
  if (typeof value.capturePath !== "string" || !fs.existsSync(value.capturePath))
    throw new Error("Missing post-operation dynamic capture");
  if (value.binarySha256 !== binarySha256) throw new Error("Dynamic binary provenance mismatch");
  return value.state;
}
interface KrrDynamicCaptureIdentity {
  schema: "krr-html84-raw-condition-v1";
  conditionId: string;
  caseId: string;
  state: string;
  operationKind: string;
  executionNonce: string;
  htmlSha256: string;
  binarySha256: string;
  viewport: DynamicViewport & { scale: number };
}
export type KrrDynamicCapture = KrrDynamicCaptureIdentity &
  (
    | {
        status: "observed";
        capturePath: string;
        captureSha256: string;
        stateValue: JsonValue;
        operationEvidence: Record<string, JsonValue>;
        frame: { generation: number; contentHeight: number; scrollY: number };
        targetVisible: true;
        resourceProvenance: { inventoryComplete: true; requests: JsonValue[] };
        fontProvenance: JsonValue[];
      }
    | {
        status: "unknown";
        unknownReason: string;
        stateValue?: JsonValue;
        capturePath?: string;
        captureSha256?: string;
        operationEvidence: Record<string, JsonValue>;
        diagnosticOperationEvidence?: Record<string, JsonValue>;
        observedOperationEvidence?: Record<string, JsonValue>;
        frame?: { generation: number; contentHeight?: number; scrollY?: number };
        geometry?: JsonValue[];
        targetVisible?: boolean;
        resourceProvenance?: JsonValue;
        fontProvenance?: JsonValue[];
      }
  );
export function isJsonRecord(value: JsonValue): value is Record<string, JsonValue> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
export function assertOnlyKeys(
  record: Record<string, JsonValue>,
  allowed: string[],
  name: string,
): void {
  const extra = Object.keys(record).filter((key) => !allowed.includes(key));
  if (extra.length > 0) throw new Error(`Unknown ${name} fields: ${extra.join(", ")}`);
}
