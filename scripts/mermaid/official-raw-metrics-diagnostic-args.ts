import path from "node:path";
import { parseArgs } from "node:util";
import type { DiagramThemeName } from "./diagram_theme";
import type { RawMetricsDiagnosticOptions } from "./official-raw-metrics-diagnostic-options";
import type { OfficialReferenceMode } from "./official-reference-mode";
import type { MermaidConfig } from "./official-renderer-types";
export interface BBoxObservation {
  callIndex: number;
  tagName: string;
  id: string | null;
  className: string | null;
  transform: string | null;
  text: string | null;
  finalClassName: string | null;
  finalTransform: string | null;
  finalText: string | null;
  fontFamily: string;
  fontSize: string;
  fontWeight: string;
  localBox: { x: number; y: number; width: number; height: number } | null;
  error: string | null;
  textGeometry: SvgTextGeometryObservation[];
  textGeometryError: string | null;
}
export interface SvgLengthListObservation {
  attribute: string | null;
  items: Array<{
    value: number | null;
    valueInSpecifiedUnits: number | null;
    unitType: number | null;
  }>;
  diagnosticError: string | null;
}
export interface SvgTextGeometryObservation {
  tagName: string;
  id: string | null;
  className: string | null;
  text: string | null;
  x: SvgLengthListObservation;
  y: SvgLengthListObservation;
  dx: SvgLengthListObservation;
  dy: SvgLengthListObservation;
  startPosition: { x: number; y: number } | null;
  startPositionDiagnosticError: string | null;
  diagnosticError: string | null;
}
export interface CanvasMeasureTextObservation {
  callIndex: number;
  text: string;
  font: string;
  textAlign: string;
  textBaseline: string;
  width: number;
  actualBoundingBoxLeft: number | null;
  actualBoundingBoxRight: number | null;
  actualBoundingBoxAscent: number | null;
  actualBoundingBoxDescent: number | null;
}
export interface RawMetricsDiagnosticReceipt {
  schema: "katana-mermaid-raw-metrics-diagnostic-v1";
  diagnosticOnly: true;
  accepted: false;
  slug: string;
  sourceManifestSha256: string;
  canonicalSourceSha256: string;
  expectedPrimarySvgSha256: string;
  actualRawSvgSha256: string;
  usableForDiagnosis: boolean;
  output: {
    svg: string;
    bbox: string;
    canvas: string;
  };
  bboxCallCount: number;
  canvasMeasureTextCallCount: number;
}
export interface DiagnosticManifest {
  manifestPath: string;
  slug: string;
  canonicalSource: string;
  mermaidConfig: MermaidConfig;
  theme: DiagramThemeName;
  referenceMode: OfficialReferenceMode;
  mermaidJs: string;
  mermaidZenumlJs: string;
  primarySvgSha256: string;
}
export interface RawMetricsSnapshot {
  bboxCalls: BBoxObservation[];
  canvasMeasureTextCalls: CanvasMeasureTextObservation[];
}
export interface BrowserBBoxObservation extends BBoxObservation {
  node: SVGGraphicsElement;
}
export interface BrowserRawMetricsSnapshot {
  bboxCalls: BrowserBBoxObservation[];
  canvasMeasureTextCalls: CanvasMeasureTextObservation[];
}
export interface RenderedRawSvg {
  svg: string;
  diagramType: string;
}
export function parseRawMetricsDiagnosticArgs(
  args: readonly string[],
): RawMetricsDiagnosticOptions {
  const { values, positionals } = parseArgs({
    args: [...args],
    options: {
      manifest: { type: "string" },
      "output-dir": { type: "string" },
    },
    strict: true,
    allowPositionals: false,
  });
  if (
    positionals.length !== 0 ||
    typeof values.manifest !== "string" ||
    typeof values["output-dir"] !== "string"
  ) {
    throw new Error(
      "Usage: bun run scripts/mermaid/official_raw_metrics_diagnostic.ts --manifest ABSOLUTE_MANIFEST --output-dir ABSOLUTE_OUTPUT_DIR",
    );
  }
  return {
    manifestPath: path.resolve(values.manifest),
    outputDir: path.resolve(values["output-dir"]),
  };
}

export type MetricsWindow = Window & {
  __katanaRawMetrics?: {
    bboxCalls: BrowserBBoxObservation[];
    canvasMeasureTextCalls: CanvasMeasureTextObservation[];
  };
};
