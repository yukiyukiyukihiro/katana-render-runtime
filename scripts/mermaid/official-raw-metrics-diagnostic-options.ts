export const VIEWPORT = { width: 1520, height: 845, deviceScaleFactor: 1 } as const;
export const OUTPUT_FILES = {
  svg: "raw.svg",
  bbox: "bbox.json",
  canvas: "canvas.json",
  receipt: "diagnostic.json",
} as const;
export interface RawMetricsDiagnosticOptions {
  manifestPath: string;
  outputDir: string;
}
