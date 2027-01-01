import fs from "node:fs";
import path from "node:path";
import { FixtureRepository } from "./diagram_update_fixtures";
import { runStep } from "./managed-full-compare-language-acceptance";
import {
  assertWriterResponse,
  candidateFixtureArgumentPairs,
  type WriterResponse,
} from "./managed-full-compare-language-candidate-fixture-argument-pairs";
import {
  assertNativeFrameInputs,
  captureNativeFrame,
} from "./managed-full-compare-language-capture-native-frame";
import { parseChildJson } from "./managed-full-compare-process";
import type { prepareLanguage } from "./managed-language-inputs";
import { requireNativeRenderInventory } from "./native-render-provenance";
export function renderLanguage(context: ReturnType<typeof prepareLanguage>) {
  const {
    request,
    language,
    buildReceiptPath,
    binaryPath,
    outputRoot,
    steps,
    input,
    workspace,
    svgDirectory,
    candidateFixtures,
    rasterAttempt,
    rasterPairs,
    sessionConfig,
    rasterEvidence,
    rasterReceipt,
    slugs,
  } = context;
  let { nativeFrameEvidence, nativeEvidenceValue } = context;
  const session = runStep(request, outputRoot, steps, `${language}-candidate-session`, [
    request.tools.bun.path,
    "run",
    "scripts/mermaid/raster-production-session.ts",
    "--template",
    input.officialTemplate.path,
    "--template-sha256",
    input.officialTemplate.sha256,
    "--fixtures",
    candidateFixtures,
    "--attempt",
    rasterAttempt,
    "--output",
    rasterPairs,
    "--config",
    sessionConfig,
    "--role",
    "candidate",
  ]);
  const sessionResponse = parseChildJson<WriterResponse>(session, "candidate session writer");
  assertWriterResponse(sessionResponse, sessionConfig, slugs, "candidate");
  const candidateFixtureArguments = candidateFixtureArgumentPairs(candidateFixtures);

  runStep(request, outputRoot, steps, `${language}-native-render`, [
    request.tools.bun.path,
    "run",
    "scripts/mermaid/native-render-provenance.ts",
    ...candidateFixtureArguments.nativeRender,
    "--fixture-glob",
    "*.md",
    "--output-dir",
    svgDirectory,
    "--binary",
    binaryPath,
    "--runtime",
    request.runtime.path,
    "--build-receipt",
    buildReceiptPath,
  ]);
  const fixtures = new FixtureRepository(candidateFixtures).list();
  const nativeBindings = requireNativeRenderInventory(
    path.join(svgDirectory, "render-bindings.json"),
    fixtures,
    svgDirectory,
  );
  if (nativeBindings.size !== slugs.length || slugs.some((slug) => !nativeBindings.has(slug))) {
    throw new Error(`${language} native render receipt differs from the fixed inventory`);
  }
  runStep(request, outputRoot, steps, `${language}-raster-process`, [
    request.tools.python.path,
    "scripts/mermaid/produce_raster_process_evidence.py",
    "--config",
    sessionConfig,
    "--config-sha256",
    sessionResponse.sha256,
    "--role",
    "candidate",
    "--bun",
    request.tools.bun.path,
    ...candidateFixtureArguments.rasterProcess,
    "--input",
    svgDirectory,
    "--output",
    rasterPairs,
    "--fixture-glob",
    "*.md",
    "--mermaid-js",
    request.tools.mermaidJs.path,
    "--mermaid-zenuml-js",
    request.tools.mermaidZenUmlJs.path,
  ]);
  if (!fs.existsSync(rasterEvidence) || !fs.existsSync(rasterReceipt)) {
    throw new Error(`${language} raster producer omitted its process evidence or receipt`);
  }
  if (nativeEvidenceValue !== undefined) {
    assertNativeFrameInputs(nativeEvidenceValue, svgDirectory, rasterPairs, slugs);
  }
  if (input.nativeFrameCapture !== undefined) {
    const captured = captureNativeFrame(
      request,
      language,
      input.nativeFrameCapture,
      svgDirectory,
      rasterPairs,
      workspace,
      slugs,
    );
    nativeEvidenceValue = captured.evidence;
    nativeFrameEvidence = captured.pin;
  }

  return { ...context, nativeFrameEvidence, nativeEvidenceValue };
}
