import type { JsonValue } from "./dynamic-state";
import type {
  CapturePlan,
  CatalogCapturePlan,
  CatalogDiagnosticCapturePlan,
  CatalogPlanWrite,
  CatalogSystemFontsPlan,
  CatalogValidateBinaryClosurePlan,
  CatalogValidateCapturesPlan,
  CatalogValidatePlan,
  LegacyCaptureMode,
  ReportsPlan,
} from "./fidelity-acceptance-cli-mode-schema";
export interface CatalogFontProbeValidation {
  report: JsonValue;
  request: PinnedProbeFile;
  response: PinnedProbeFile;
  requestCaptures: Array<{ [key: string]: JsonValue }>;
  responseCaptures: Array<{ [key: string]: JsonValue }>;
}
export interface PinnedProbeFile {
  path: string;
  sha256: string;
  size?: number;
}
export type FidelityAcceptancePlan =
  | CapturePlan
  | ReportsPlan
  | CatalogPlanWrite
  | CatalogDiagnosticCapturePlan
  | CatalogSystemFontsPlan
  | CatalogCapturePlan
  | CatalogValidatePlan
  | CatalogValidateCapturesPlan
  | CatalogValidateBinaryClosurePlan;
export const capturePlans: Record<LegacyCaptureMode, CapturePlan> = {
  "input-state-final": {
    kind: "input-state",
    buildReport: "tmp/html-fidelity/input-state/test-build.jsonl",
    output: "tmp/html-fidelity/input-state",
    threshold: 99,
  },
  "input-state-interim": {
    kind: "input-state",
    buildReport: "tmp/html-fidelity/input-state-interim/test-build.jsonl",
    output: "tmp/html-fidelity/input-state-interim",
    threshold: 90,
    options: { phase: "interim" },
  },
  "input-state-release95": {
    kind: "input-state",
    buildReport: "tmp/html-fidelity/input-state-release95/test-build.jsonl",
    output: "tmp/html-fidelity/input-state-release95",
    threshold: 95,
    options: { phase: "release95" },
  },
  "dynamic-final": {
    kind: "dynamic",
    buildReport: "tmp/html-fidelity/dynamic/test-build.jsonl",
    output: "tmp/html-fidelity/dynamic",
    threshold: 99,
  },
  "dynamic-interim": {
    kind: "dynamic",
    buildReport: "tmp/html-fidelity/dynamic-interim/test-build.jsonl",
    output: "tmp/html-fidelity/dynamic-interim",
    threshold: 90,
    options: { phase: "interim" },
  },
  "dynamic-release95": {
    kind: "dynamic",
    buildReport: "tmp/html-fidelity/dynamic-release95/test-build.jsonl",
    output: "tmp/html-fidelity/dynamic-release95",
    threshold: 95,
    options: { phase: "release95" },
  },
};
