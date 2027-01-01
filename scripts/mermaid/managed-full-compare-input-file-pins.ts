import type { ManagedFullCompareRequest } from "./managed-full-compare-input-output-root";
export function allFilePins(
  request: ManagedFullCompareRequest,
): Map<string, { path: string; sha256: string }> {
  const pins = new Map<string, { path: string; sha256: string }>();
  const add = (pin: { path: string; sha256: string }) => {
    const previous = pins.get(pin.path);
    if (previous !== undefined && previous.sha256 !== pin.sha256) {
      throw new Error(`Conflicting pinned SHA values for ${pin.path}`);
    }
    pins.set(pin.path, pin);
  };
  add(request.sourceManifest);
  add(request.protectedRegistry);
  add(request.runtime);
  for (const pin of Object.values(request.tools)) add(pin);
  for (const language of [request.languages.en, request.languages.ja]) {
    add(language.officialTemplate);
    add(language.officialReceipt);
    add(language.officialProcessEvidence);
    if (language.nativeFrameEvidence !== undefined) add(language.nativeFrameEvidence);
    if (language.nativeFrameCapture !== undefined) {
      add(language.nativeFrameCapture.probeBinary);
      add(language.nativeFrameCapture.config);
      add(language.nativeFrameCapture.fontContext);
      add(language.nativeFrameCapture.buildProof.bundleManifest);
    }
  }
  return pins;
}
