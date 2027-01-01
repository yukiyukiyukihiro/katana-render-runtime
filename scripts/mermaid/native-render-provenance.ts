import fs from "node:fs";
import path from "node:path";
import type { Fixture } from "./diagram_update_fixtures";
import { fileSha256 } from "./mermaid-pair-manifest";
import {
  type NativeBuildReceiptSummary,
  sameFileRecords,
  verifyNativeBuildReceipt,
} from "./native-build-receipt";
import { type NativeRenderBatchResult, renderNativeFixtureBatch } from "./native-render-batch";
import { captureCodePins } from "./native-render-provenance-argv";
import { renderFixture } from "./native-render-provenance-fixture";
import { assertDirectoryWithoutSymlink } from "./native-render-provenance-inventory";
import { parseNativeRenderOptions } from "./native-render-provenance-options";
import { prepareRender } from "./native-render-provenance-prepare";
import type { NativeRenderRow, Options } from "./native-render-provenance-row";

export { validateCliAttestation } from "./native-render-provenance-cli-attestation";
export {
  requireNativeRenderBinding,
  requireNativeRenderInventory,
} from "./native-render-provenance-inventory";
export { parseNativeRenderOptions } from "./native-render-provenance-options";
export type {
  CliAttestationExpected,
  NativeRenderReceipt,
  NativeRenderRow,
  VerifiedNativeRenderBinding,
} from "./native-render-provenance-row";

if (import.meta.main) {
  void run(parseNativeRenderOptions(process.argv.slice(2))).catch((error) => {
    const detail = error instanceof Error ? error.message : String(error);
    console.error(detail);
    process.exitCode = 1;
  });
}
async function run(input: Options) {
  const prepared = prepareRender(input);
  fs.mkdirSync(input.outputDir, { recursive: true });
  assertDirectoryWithoutSymlink(input.outputDir, "native renderer output directory");
  const rendered = prepared.fixtures.filter(
    (fixture) => (fixture.originalFenceSource ?? "").trim() !== "",
  );
  const skippedEmpty = prepared.fixtures
    .filter((fixture) => (fixture.originalFenceSource ?? "").trim() === "")
    .map((fixture) => ({ slug: fixture.slug, reason: "empty captured fence body" }));
  const renderedResult = await renderFixtures(
    rendered,
    input,
    prepared.build,
    input.renderConcurrency,
  );
  const rows = renderedResult.rows;
  const afterBuild = verifyNativeBuildReceipt(input.buildReceipt, input.binary, input.runtime);
  const afterCodePins = captureCodePins();
  const codeStable = sameFileRecords(prepared.beforeCodePins, afterCodePins);
  const success =
    codeStable &&
    afterBuild.receiptSha256 === prepared.build.receiptSha256 &&
    afterBuild.sourceDigest === prepared.build.sourceDigest &&
    rows.length === rendered.length &&
    rows.every(
      (row) =>
        row.exitStatus === 0 &&
        row.spawnError === null &&
        row.renderError === null &&
        row.inputMarkdownSha256 === row.inputMarkdownSha256After &&
        row.outputSvgSha256 !== null,
    ) &&
    renderedResult.errors.length === 0;
  const receipt = {
    schema: "katana-mermaid-native-render-bindings-v1",
    diagnosticOnly: true,
    accepted: false,
    formalAccepted: false,
    referenceMode: "strictVendorOriginal",
    referenceScope: "formal",
    workingDirectory: process.cwd(),
    sourceParserPath: path.relative(process.cwd(), prepared.sourceParserPath),
    sourceParserSha256Before: prepared.sourceParserSha256,
    sourceParserSha256After: fileSha256(prepared.sourceParserPath),
    effectiveVendorConfigObserved: false,
    vendorCacheBranchObserved: false,
    externalRuntimeConfigObserved: false,
    binaryPath: input.binary,
    binarySha256Before: prepared.build.binarySha256,
    binarySha256: prepared.build.binarySha256,
    binarySha256After: fileSha256(input.binary),
    runtimePath: input.runtime,
    runtimeSha256:
      prepared.build.runtimeAssetPins.find((item) => item.path === input.runtime)?.sha256 ?? "",
    sourceManifestPath: prepared.build.sourceManifestPath,
    sourceManifestSha256: prepared.build.sourceManifestSha256,
    sourceDigest: prepared.build.sourceDigest,
    sourceFileCount: prepared.build.sourceFileCount,
    sourceCurrentPins: prepared.build.sourceFiles,
    codePins: prepared.beforeCodePins,
    buildReceiptPath: prepared.build.receiptPath,
    buildReceiptSha256: prepared.build.receiptSha256,
    cargoLockPath: prepared.build.cargoLockPath,
    cargoLockSha256: prepared.build.cargoLockSha256,
    runtimeAssetPins: prepared.build.runtimeAssetPins,
    fixturesDir: input.fixturesDir,
    fixtureGlob: input.fixtureGlob,
    expectedFenceCount: prepared.fixtures.length,
    expectedNonemptyCount: rendered.length,
    skippedEmpty,
    outputCount: rows.length,
    renderConcurrency: input.renderConcurrency,
    errors: renderedResult.errors,
    status: success ? "completed" : "failed",
    rows,
  };
  const receiptPath = path.join(
    input.outputDir,
    success ? "render-bindings.json" : "render-bindings.failed.json",
  );
  fs.writeFileSync(receiptPath, `${JSON.stringify(receipt, null, 2)}\n`, { flag: "wx" });
  if (!success)
    throw new Error(
      `Native renderer did not produce a complete strict source binding receipt: ${receiptPath}`,
    );
}
async function renderFixtures(
  fixtures: Fixture[],
  input: Options,
  build: NativeBuildReceiptSummary,
  concurrency: 1 | 2,
): Promise<{ rows: NativeRenderRow[]; errors: string[] }> {
  const batch = await renderNativeFixtureBatch(fixtures, concurrency, async (fixture) => {
    const row = await renderFixture(fixture, input, build);
    return { row, renderError: row.renderError } satisfies NativeRenderBatchResult;
  });
  return {
    rows: batch.results.flatMap(({ result }) => (result.row === null ? [] : [result.row])),
    errors: batch.errors,
  };
}
