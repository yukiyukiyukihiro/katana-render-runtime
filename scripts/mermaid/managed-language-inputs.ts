import fs from "node:fs";
import path from "node:path";
import type { LanguageName, ManagedFullCompareRequest } from "./managed-full-compare-input";
import { type FixtureSourcePin, validateLanguageInventory } from "./managed-full-compare-input";
import {
  assertNativeFrameInputMode,
  createEmptyDirectory,
  type ManagedStep,
  runStep,
} from "./managed-full-compare-language-acceptance";
import {
  copyNonemptyFixtures,
  loadNativeFrameEvidence,
} from "./managed-full-compare-language-candidate-fixture-argument-pairs";
import { parseChildJson, requireCommandSuccess } from "./managed-full-compare-process";
import {
  nativeFrameBuildProofArgv,
  requireNativeFrameBuildFacts,
} from "./native-frame-build-proof";

export function prepareLanguage(
  request: ManagedFullCompareRequest,
  language: LanguageName,
  buildReceiptPath: string,
  binaryPath: string,
  outputRoot: string,
  steps: ManagedStep[],
  expectedFixtureSources: FixtureSourcePin[],
) {
  const input = request.languages[language],
    workspace = path.join(outputRoot, language),
    svgDirectory = path.join(workspace, "candidate-svg"),
    candidateFixtures = path.join(workspace, "canonical-nonempty-fixtures"),
    rasterAttempt = path.join(workspace, "candidate-raster-attempt"),
    rasterPairs = path.join(workspace, "candidate-raster-pairs"),
    sessionConfig = path.join(workspace, "candidate-raster-session.json"),
    rasterEvidence = path.join(rasterAttempt, "raster-process-evidence.json"),
    rasterReceipt = path.join(rasterAttempt, "raster-production-receipt.json"),
    bindingConfig = path.join(workspace, "fresh-raster-comparison-binding.json"),
    comparisonDirectory = path.join(workspace, "comparison");
  fs.mkdirSync(workspace, { mode: 0o700 });
  createEmptyDirectory(svgDirectory);
  createEmptyDirectory(rasterAttempt);
  createEmptyDirectory(rasterPairs);
  const inventory = validateLanguageInventory(request, language, expectedFixtureSources);
  const slugs = inventory.slugs;
  assertNativeFrameInputMode(input);
  const capturePins = input.nativeFrameCapture;
  if (capturePins === undefined) throw new Error("Native frame managed capture pins are missing");
  const buildProof = runStep(
    request,
    outputRoot,
    steps,
    `${language}-native-frame-build-proof`,
    nativeFrameBuildProofArgv(request.tools.python.path, request.repositoryRoot, capturePins),
  );
  requireCommandSuccess(buildProof);
  requireNativeFrameBuildFacts(
    parseChildJson<unknown>(buildProof, "native frame build proof"),
    capturePins,
    request.tools.cargo.sha256,
  );
  const suppliedNativeEvidence = loadNativeFrameEvidence(request, input, language, slugs);
  const nativeEvidenceValue = suppliedNativeEvidence?.evidence;
  const nativeFrameEvidence = suppliedNativeEvidence?.pin;
  copyNonemptyFixtures(input.fixtures, candidateFixtures, inventory.sources, slugs);
  createEmptyDirectory(comparisonDirectory);

  return {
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
    bindingConfig,
    comparisonDirectory,
    inventory,
    slugs,
    nativeFrameEvidence,
    nativeEvidenceValue,
    buildProof,
  };
}
