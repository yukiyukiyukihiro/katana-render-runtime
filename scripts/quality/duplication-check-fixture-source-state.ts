import { sha256, type validateReport } from "./duplication-check";
export const resourcesRoot =
  "crates/katana-render-runtime/src/markdown/drawio_renderer/js_runtime/resources";
export const repo = "/repo";
export const firstPath = `${repo}/crates/first.rs`;
export const secondPath = `${repo}/scripts/second.py`;
export const firstText = "first source";
export const secondText = "second source";
export const manifestRelativePath = `${resourcesRoot}/drawio-resource-manifest.json`;
export function sourceState() {
  const paths = [firstPath, secondPath];
  const hashes = new Map([
    [firstPath, sha256(firstText)],
    [secondPath, sha256(secondText)],
  ]);
  const policy: Parameters<typeof validateReport>[5] = {
    version: 1,
    engine: "jscpd@5.4.1",
    minLines: 8,
    minTokens: 75,
    mode: "mild",
    formats: ["rust", "typescript", "javascript", "python"],
    roots: ["crates", "scripts", "tests"],
    excludes: ["generated", "vendor", "target", "node_modules"],
    assetManifest: manifestRelativePath,
    assetResourcesRoot: resourcesRoot,
    assetSourceKinds: ["drawio-shapes", "drawio-webapp"],
    assetBoundaryReason:
      "Exclude only unchanged Draw.io JavaScript assets explicitly owned by the upstream resource manifest; repository-owned helpers and tests remain in scope.",
    exceptions: [],
  };
  return { paths, before: hashes, after: new Map(hashes), policy };
}
