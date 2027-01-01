import fs from "node:fs";
import path from "node:path";
import { fileSha256, sha256 } from "./mermaid-pair-manifest";
import {
  type BrowserRawMetricsSnapshot,
  parseRawMetricsDiagnosticArgs,
  type RawMetricsDiagnosticReceipt,
  type RawMetricsSnapshot,
  type RenderedRawSvg,
} from "./official-raw-metrics-diagnostic-args";
import { buildRawMetricsDiagnosticReceipt } from "./official-raw-metrics-diagnostic-build-receipt";
import { installRawMetricsObserver } from "./official-raw-metrics-diagnostic-install-observer";
import { readDiagnosticManifest } from "./official-raw-metrics-diagnostic-manifest";
import {
  OUTPUT_FILES,
  type RawMetricsDiagnosticOptions,
  VIEWPORT,
} from "./official-raw-metrics-diagnostic-options";
import { OfficialMermaidRenderer, PlaywrightLoader } from "./official-renderer";
import { OfficialRendererDeterminism } from "./official-renderer-determinism";
import type { MermaidConfig, MermaidI18nWindow } from "./official-renderer-types";

export {
  type BBoxObservation,
  type CanvasMeasureTextObservation,
  parseRawMetricsDiagnosticArgs,
  type RawMetricsDiagnosticReceipt,
  type SvgLengthListObservation,
  type SvgTextGeometryObservation,
} from "./official-raw-metrics-diagnostic-args";
export {
  buildRawMetricsDiagnosticReceipt,
  isRawSvgUsableForDiagnosis,
} from "./official-raw-metrics-diagnostic-build-receipt";
export type { RawMetricsDiagnosticOptions } from "./official-raw-metrics-diagnostic-options";
export { resolveManifestStagePath } from "./official-raw-metrics-diagnostic-resolve-manifest-stage-path";
export async function runRawMetricsDiagnostic(
  options: RawMetricsDiagnosticOptions,
): Promise<RawMetricsDiagnosticReceipt> {
  const manifest = readDiagnosticManifest(options.manifestPath);
  const sourceManifestSha256 = fileSha256(manifest.manifestPath);
  const renderer = new OfficialMermaidRenderer({
    outputDir: options.outputDir,
    mermaidJs: manifest.mermaidJs,
    mermaidZenumlJs: manifest.mermaidZenumlJs,
    theme: manifest.theme,
    referenceMode: manifest.referenceMode,
    referenceScope: "diagnostic",
  });
  const playwright = await new PlaywrightLoader().load();
  const browser = await playwright.chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: VIEWPORT, deviceScaleFactor: 1 });
  try {
    await page.setContent(renderer.baseHtml(), { waitUntil: "load" });
    await OfficialRendererDeterminism.install(page);
    await page.addScriptTag({ path: manifest.mermaidJs });
    await page.addScriptTag({ path: manifest.mermaidZenumlJs });
    await installRawMetricsObserver(page);
    const rendered = await page.evaluate(renderRawMermaid, {
      config: manifest.mermaidConfig,
      slug: manifest.slug,
      source: manifest.canonicalSource,
    });
    const snapshot = await page.evaluate(readRawMetricsSnapshot);
    const rawSvg = Buffer.from(rendered.svg, "utf8");
    const actualRawSvgSha256 = sha256(rawSvg);
    const receipt = buildRawMetricsDiagnosticReceipt({
      slug: manifest.slug,
      sourceManifestSha256,
      canonicalSourceSha256: sha256(Buffer.from(manifest.canonicalSource, "utf8")),
      expectedPrimarySvgSha256: manifest.primarySvgSha256,
      actualRawSvgSha256,
      bboxCallCount: snapshot.bboxCalls.length,
      canvasMeasureTextCallCount: snapshot.canvasMeasureTextCalls.length,
    });
    writeDiagnosticOutputs(options.outputDir, rawSvg, snapshot, receipt);
    return receipt;
  } finally {
    await page.close();
    await browser.close();
  }
}
function renderRawMermaid({
  config,
  slug,
  source,
}: {
  config: MermaidConfig;
  slug: string;
  source: string;
}): Promise<RenderedRawSvg> {
  const runtime = window as MermaidI18nWindow;
  const mermaid = runtime.mermaid;
  if (mermaid === undefined) throw new Error("Vendor Mermaid runtime was not registered");
  const zenuml = runtime["mermaid-zenuml"];
  if (zenuml === undefined) throw new Error("Vendor ZenUML runtime was not registered");
  mermaid.initialize(config);
  return mermaid.registerExternalDiagrams([zenuml]).then(() =>
    mermaid.render(`official-${slug}`, source).then((result) => ({
      svg: result.svg,
      diagramType: result.diagramType,
    })),
  );
}
function readRawMetricsSnapshot(): RawMetricsSnapshot {
  const host = window as Window & {
    __katanaRawMetrics?: BrowserRawMetricsSnapshot;
  };
  if (host.__katanaRawMetrics === undefined) {
    throw new Error("Raw metrics observer is not registered");
  }
  return {
    bboxCalls: host.__katanaRawMetrics.bboxCalls.map(({ node, ...call }) => ({
      ...call,
      finalClassName: node.getAttribute("class"),
      finalTransform: node.getAttribute("transform"),
      finalText: node.textContent,
    })),
    canvasMeasureTextCalls: host.__katanaRawMetrics.canvasMeasureTextCalls,
  };
}
function writeDiagnosticOutputs(
  outputDir: string,
  rawSvg: Buffer,
  snapshot: RawMetricsSnapshot,
  receipt: RawMetricsDiagnosticReceipt,
) {
  const directory = path.resolve(outputDir);
  fs.mkdirSync(directory, { recursive: true });
  fs.writeFileSync(path.join(directory, OUTPUT_FILES.svg), rawSvg, { flag: "wx" });
  fs.writeFileSync(
    path.join(directory, OUTPUT_FILES.bbox),
    `${JSON.stringify(
      {
        schema: "katana-mermaid-svg-bbox-observations-v1",
        diagnosticOnly: true,
        accepted: false,
        calls: snapshot.bboxCalls,
      },
      null,
      2,
    )}\n`,
    { flag: "wx" },
  );
  fs.writeFileSync(
    path.join(directory, OUTPUT_FILES.canvas),
    `${JSON.stringify(
      {
        schema: "katana-mermaid-canvas-measure-text-observations-v1",
        diagnosticOnly: true,
        accepted: false,
        calls: snapshot.canvasMeasureTextCalls,
      },
      null,
      2,
    )}\n`,
    { flag: "wx" },
  );
  fs.writeFileSync(
    path.join(directory, OUTPUT_FILES.receipt),
    `${JSON.stringify(receipt, null, 2)}\n`,
    { flag: "wx" },
  );
}
if (import.meta.main) {
  try {
    const options = parseRawMetricsDiagnosticArgs(process.argv.slice(2));
    const receipt = await runRawMetricsDiagnostic(options);
    process.stdout.write(`${JSON.stringify(receipt)}\n`);
  } catch (error) {
    const detail = error instanceof Error ? error.message : String(error);
    process.stderr.write(`${detail}\n`);
    process.exitCode = 1;
  }
}
