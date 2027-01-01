import type { JsonValue } from "./dynamic-state";
export const STAGE90_THRESHOLD = 90;
export const REQUIRED_PHASES = ["cold", "warm", "re-display", "full-Y", "post-operation"] as const;
export type StageImageKind = "viewport" | "scroll" | "toc" | "state";
export interface StageViewport {
  width: number;
  height: number;
  scale: number;
}
export interface Html84ConditionIdentity {
  conditionId: string;
  caseId: string;
  state: string;
  operationKind: string;
  targetSelector?: string;
  viewport: StageViewport;
  sourceSha256: string;
  binarySha256: string;
}
export function strictText(value: JsonValue | undefined, name: string): string {
  if (typeof value !== "string" || value.length === 0) throw new Error(`invalid ${name}`);
  return value;
}
