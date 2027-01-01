import {
  appendNativePixel,
  type MarkerInput,
  type NativeDiagnosticCase,
  type NativePixel,
  nativeAssertionPath,
  normalizeFixturePath,
  validateNativeSamples,
} from "./svg-marker-browser-diagnostic-native-case";
export function parseNativeDiagnostics(
  text: string,
  crateRoot: string,
  allowedInputs: readonly MarkerInput[],
): NativeDiagnosticCase[] {
  const allowed = new Map(allowedInputs.map((entry) => [entry.input, entry]));
  if (allowed.size !== 48) throw new Error("invalid marker input set");
  const groups: NativeDiagnosticCase[] = [];
  let pending: NativePixel[] = [];
  for (const line of text.split(/\r?\n/u)) {
    appendNativePixel(line, pending);
    const inputPath = nativeAssertionPath(line);
    if (inputPath === undefined) continue;
    groups.push(finishNativeCase(inputPath, pending, crateRoot, allowed, groups));
    pending = [];
  }
  requireCompleteNativeInventory(pending, groups, allowed.size);
  return groups;
}
function finishNativeCase(
  inputPath: string,
  samples: NativePixel[],
  crateRoot: string,
  allowed: ReadonlyMap<string, MarkerInput>,
  existing: readonly NativeDiagnosticCase[],
): NativeDiagnosticCase {
  if (samples.length === 0) throw new Error("native fixture has no logged pixels");
  const input = normalizeFixturePath(inputPath, crateRoot);
  const dimensions = allowed.get(input);
  if (!dimensions || existing.some((entry) => entry.input === input)) {
    throw new Error("native fixture path is unknown or duplicated");
  }
  validateNativeSamples(samples, dimensions.requestedWidth, dimensions.requestedHeight);
  return { input, samples };
}
function requireCompleteNativeInventory(
  pending: readonly NativePixel[],
  groups: readonly NativeDiagnosticCase[],
  expectedCount: number,
): void {
  if (pending.length !== 0 || groups.length !== expectedCount) {
    throw new Error("native diagnostics do not cover the fixed marker inventory");
  }
}
