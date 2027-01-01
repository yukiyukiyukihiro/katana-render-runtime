import { expect } from "bun:test";
import type { EventEmitter } from "node:events";
import fs from "node:fs";
import type { Request, Response } from "playwright";
import { readKrrDynamicCapture } from "./dynamic-fidelity";
import type { JsonValue } from "./dynamic-state";
export function emitChromeResource(
  page: EventEmitter,
  input: {
    url: string;
    status?: number;
    body?: Buffer;
    bodyFailure?: boolean;
    failed?: boolean;
    pending?: boolean;
  },
): void {
  const request = { url: () => input.url, isNavigationRequest: () => false } as Request;
  page.emit("request", request);
  if (input.failed) {
    page.emit("requestfailed", request);
    return;
  }
  if (input.pending) return;
  const response = {
    request: () => request,
    status: () => input.status ?? 200,
    body: async () => {
      if (input.bodyFailure) throw new Error("body unavailable");
      return input.body ?? Buffer.alloc(0);
    },
  } as Response;
  page.emit("response", response);
  page.emit("requestfinished", request);
}
export function unknownCaptureWithObservedEvidence(input: {
  report: Record<string, JsonValue>;
  operationEvidence: Record<string, JsonValue>;
  operationKind: string;
  unknownReason: string;
}): Record<string, JsonValue> {
  return {
    ...JSON.parse(JSON.stringify(input.report)),
    status: "unknown",
    unknownReason: input.unknownReason,
    operationEvidence: {
      schema: "krr-html84-operation-evidence-v1",
      kind: input.operationKind,
      status: "unknown",
      reason: input.unknownReason,
    },
    observedOperationEvidence: input.operationEvidence,
  };
}
export function invalidOperationStatusEvidence(
  evidence: Record<string, JsonValue>,
): Record<string, JsonValue>[] {
  const withoutStatus = Object.fromEntries(
    Object.entries(evidence).filter(([key]) => key !== "status"),
  ) as Record<string, JsonValue>;
  return [{ ...evidence, status: "unknown" }, withoutStatus, { ...evidence, status: true }];
}
export function expectUnknownCapturePreservesObservedEvidence(input: {
  reportPath: string;
  report: Record<string, JsonValue>;
  expected: Parameters<typeof readKrrDynamicCapture>[1];
  operationEvidence: Record<string, JsonValue>;
  operationKind: string;
  unknownReason: string;
}): Record<string, JsonValue> {
  const report = unknownCaptureWithObservedEvidence(input);
  fs.writeFileSync(input.reportPath, JSON.stringify(report));
  const capture = readKrrDynamicCapture(input.reportPath, input.expected);
  expect(capture.status).toBe("unknown");
  if (capture.status === "unknown")
    expect(capture.observedOperationEvidence).toEqual(input.operationEvidence);
  return report;
}
