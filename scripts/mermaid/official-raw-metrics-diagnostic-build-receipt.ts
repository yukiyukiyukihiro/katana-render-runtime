import type { RawMetricsDiagnosticReceipt } from "./official-raw-metrics-diagnostic-args";
import { OUTPUT_FILES } from "./official-raw-metrics-diagnostic-options";
export function isRawSvgUsableForDiagnosis(
  expectedPrimarySvgSha256: string,
  actualRawSvgSha256: string,
): boolean {
  return expectedPrimarySvgSha256 === actualRawSvgSha256;
}
export function buildRawMetricsDiagnosticReceipt(input: {
  slug: string;
  sourceManifestSha256: string;
  canonicalSourceSha256: string;
  expectedPrimarySvgSha256: string;
  actualRawSvgSha256: string;
  bboxCallCount: number;
  canvasMeasureTextCallCount: number;
}): RawMetricsDiagnosticReceipt {
  return {
    schema: "katana-mermaid-raw-metrics-diagnostic-v1",
    diagnosticOnly: true,
    accepted: false,
    slug: input.slug,
    sourceManifestSha256: input.sourceManifestSha256,
    canonicalSourceSha256: input.canonicalSourceSha256,
    expectedPrimarySvgSha256: input.expectedPrimarySvgSha256,
    actualRawSvgSha256: input.actualRawSvgSha256,
    usableForDiagnosis: isRawSvgUsableForDiagnosis(
      input.expectedPrimarySvgSha256,
      input.actualRawSvgSha256,
    ),
    output: {
      svg: OUTPUT_FILES.svg,
      bbox: OUTPUT_FILES.bbox,
      canvas: OUTPUT_FILES.canvas,
    },
    bboxCallCount: input.bboxCallCount,
    canvasMeasureTextCallCount: input.canvasMeasureTextCallCount,
  };
}
