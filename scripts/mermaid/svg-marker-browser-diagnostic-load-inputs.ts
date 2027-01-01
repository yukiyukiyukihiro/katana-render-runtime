import fs from "node:fs";
import path from "node:path";
import { fixturePath, parseMarkerInventory } from "./svg-marker-browser-capture";
import {
  type CaseImages,
  type DiagnosticInputs,
  digest,
  inventoryCategories,
  type NativeFailureComparison,
  parseCaptureManifest,
  resolvePinnedCapturePath,
  type SvgMarkerBrowserDiagnosticOptions,
} from "./svg-marker-browser-diagnostic-capture-manifest";
import {
  type CaptureManifest,
  FIXTURE_RELATIVE,
  INVENTORY_RELATIVE,
  type MarkerInput,
  type MarkerInventory,
} from "./svg-marker-browser-diagnostic-native-case";
import { parseNativeDiagnostics } from "./svg-marker-browser-diagnostic-native-diagnostics";
import { countRgbaDifferences, readStableRgbaPng } from "./svg-marker-image";
import {
  type NativeFailureArtifact,
  readNativeFailureArtifacts,
} from "./svg-marker-native-artifact";

function readMarkerInventory(repoRoot: string): { bytes: Uint8Array; value: MarkerInventory } {
  const bytes = fs.readFileSync(path.join(repoRoot, INVENTORY_RELATIVE));
  try {
    return {
      bytes,
      value: parseMarkerInventory(JSON.parse(bytes.toString("utf8")) as unknown),
    };
  } catch {
    throw new Error("marker inventory is invalid");
  }
}
function verifyInventoryFixturePins(fixtureRoot: string, inventory: MarkerInventory): void {
  for (const entry of inventory.cases) {
    const input = fixturePath(fixtureRoot, entry.input);
    const reference = fixturePath(fixtureRoot, entry.input.replace(/\.svg$/u, ".png"));
    if (
      digest(fs.readFileSync(input)) !== entry.inputSha256 ||
      digest(fs.readFileSync(reference)) !== entry.upstreamPngSha256
    ) {
      throw new Error("upstream fixture differs from its inventory pin");
    }
  }
}
function readCanonicalDiagnosticText(file: string): string {
  if (fs.realpathSync(file) !== file || !fs.statSync(file).isFile()) {
    throw new Error("diagnostic inputs must be canonical regular files");
  }
  return fs.readFileSync(file, "utf8");
}
function readCaptureManifest(
  file: string,
  inventory: MarkerInventory,
  inventorySha256: string,
): CaptureManifest {
  const text = readCanonicalDiagnosticText(file);
  try {
    return parseCaptureManifest(JSON.parse(text) as unknown, inventory, inventorySha256);
  } catch {
    throw new Error("capture manifest does not match the marker inventory");
  }
}
export function loadDiagnosticInputs(options: SvgMarkerBrowserDiagnosticOptions): DiagnosticInputs {
  const repoRoot = fs.realpathSync(options.repoRoot);
  const fixtureRoot = fs.realpathSync(path.join(repoRoot, FIXTURE_RELATIVE));
  const { bytes, value: inventory } = readMarkerInventory(repoRoot);
  const inventorySha256 = digest(bytes);
  const captureManifestPath = path.resolve(repoRoot, options.captureManifestPath);
  const nativeStderrPath = path.resolve(repoRoot, options.nativeStderrPath);
  const manifest = readCaptureManifest(captureManifestPath, inventory, inventorySha256);
  const nativeText = readCanonicalDiagnosticText(nativeStderrPath);
  verifyInventoryFixturePins(fixtureRoot, inventory);
  const nativeCases = parseNativeDiagnostics(
    nativeText,
    path.join(repoRoot, "crates/katana-render-runtime"),
    inventory.cases,
  );
  const nativeFailureArtifacts =
    options.nativeFailureRoot === undefined
      ? undefined
      : readNativeFailureArtifacts(
          path.resolve(repoRoot, options.nativeFailureRoot),
          repoRoot,
          inventory,
        );
  return {
    fixtureRoot,
    inventory,
    categoryCounts: inventoryCategories(inventory),
    manifest,
    nativeByInput: new Map(nativeCases.map((entry) => [entry.input, entry.samples])),
    nativeFailureArtifacts,
    captureRoot: fs.realpathSync(path.dirname(captureManifestPath)),
  };
}
export function readCaseImages(
  entry: MarkerInput,
  capture: CaptureManifest["captures"][number],
  inputs: DiagnosticInputs,
): CaseImages {
  const upstreamPath = fixturePath(inputs.fixtureRoot, entry.input.replace(/\.svg$/u, ".png"));
  return {
    upstream: readStableRgbaPng(
      upstreamPath,
      entry.requestedWidth,
      entry.requestedHeight,
      entry.upstreamPngSha256,
    ).pixels,
    browser: readStableRgbaPng(
      resolvePinnedCapturePath(inputs.captureRoot, capture.png.path),
      entry.requestedWidth,
      entry.requestedHeight,
      capture.png.sha256,
    ).pixels,
  };
}
export function compareNativeFailureImages(
  artifact: NativeFailureArtifact | undefined,
  images: CaseImages,
  width: number,
  height: number,
): NativeFailureComparison | undefined {
  if (!artifact) return undefined;
  const vsReference = countRgbaDifferences(artifact.pixels, images.upstream, width, height);
  if (vsReference !== artifact.differentPixels) {
    throw new Error("native failure PNG difference count differs from artifact metadata");
  }
  return {
    vsReference,
    vsBrowser: countRgbaDifferences(artifact.pixels, images.browser, width, height),
  };
}
