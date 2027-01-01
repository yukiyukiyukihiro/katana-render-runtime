import { type CallExpression, type Comment, parse } from "acorn";
import { full, fullAncestor } from "acorn-walk";
import { SourceMapGenerator } from "source-map-js";
import { runtimeBundleChecksum } from "./runtime-bundle-checksum";
export type SourceInventory = { sources: string[]; sourcesContent: string[] };
type BundleEvidenceRow = {
  definition: { name: string; outputFile: string };
  classicGeneration?: unknown;
};
export const classicBundleNames = ["drawio", "mermaid", "zenuml"];
export function requireCompleteClassicBundles<T extends BundleEvidenceRow>(
  bundles: readonly T[],
): T[] {
  const classicBundles = bundles.filter((bundle) => bundle.classicGeneration !== undefined);
  const names = classicBundles.map((bundle) => bundle.definition.name).sort();
  if (JSON.stringify(names) !== JSON.stringify(classicBundleNames))
    throw new Error("actual completed evidence must include all three classic bundles");
  return classicBundles;
}
export const invalidCliArguments: Array<[string[], string]> = [
  [[], "missing mode"],
  [["--classic-generation-evidence"], "evidence without mode"],
  [["--write", "--classic-generation-evidence"], "evidence with write"],
  [["--check", "--check"], "duplicate mode"],
  [["--check", "--write"], "conflicting modes"],
  [["--check", "--classic-generation-evidence", "--classic-generation-evidence"], "duplicate flag"],
  [["--check", "--unexpected"], "unknown argument"],
];
export const completeEvidenceRows = classicBundleNames.map((name) => ({
  definition: { name, outputFile: `${name}.js` },
  classicGeneration: {},
}));
export function sparseSource(code: string) {
  const map = new SourceMapGenerator();
  map.setSourceContent("physical.js", code);
  map.addMapping({
    generated: { line: 1, column: 0 },
    original: { line: 1, column: 0 },
    source: "physical.js",
  });
  map.addMapping({
    generated: { line: 2, column: 0 },
    original: { line: 2, column: 0 },
    source: "physical.js",
  });
  return { code, sha256: runtimeBundleChecksum(code), map: map.toString() };
}
export const allocationContracts = [
  {
    realm: "drawio",
    sourcePath:
      "crates/katana-render-runtime/src/markdown/drawio_renderer/js_runtime/drawio_svg_postprocess.js",
    owner: "katanaPostprocessDrawioSvg",
    callee: "katanaCropDrawioSvgToContent",
  },
  {
    realm: "mermaid",
    sourcePath:
      "crates/katana-render-runtime/src/markdown/mermaid_renderer/js_runtime/svg_normalize.js",
    owner: "katanaNormalizeDiagramSpecificSvg",
    callee: "katanaNormalizeReviewFeedbackSvg",
  },
] as const;
type AllocationContract = (typeof allocationContracts)[number];
export function calleeAnnotation(source: string, contract: AllocationContract): Comment {
  const comments: Comment[] = [];
  const script = parse(source, {
    ecmaVersion: "latest",
    sourceType: "script",
    onComment: comments,
  });
  const owner = script.body.find(
    (node) => node.type === "FunctionDeclaration" && node.id?.name === contract.owner,
  );
  if (owner?.type !== "FunctionDeclaration")
    throw new Error(`Actual ${contract.realm} owner missing`);
  const calls: CallExpression[] = [];
  full(owner, (node) => {
    if (
      node.type === "CallExpression" &&
      node.callee.type === "Identifier" &&
      node.callee.name === contract.callee
    )
      calls.push(node);
  });
  if (calls.length !== 1 || !calls[0])
    throw new Error(`Actual ${contract.realm} helper call is not unique`);
  const call = calls[0];
  const annotation = comments.find(
    (comment) =>
      comment.type === "Block" &&
      comment.value === "@__NOINLINE__" &&
      comment.end <= call.start &&
      source.slice(comment.end, call.start).trim() === "",
  );
  if (!annotation)
    throw new Error(`Actual ${contract.realm} helper call lacks the supported Terser annotation`);
  return annotation;
}
export function calleePlacement(source: string, contract: AllocationContract) {
  const script = parse(source, { ecmaVersion: "latest", sourceType: "script" });
  const global = script.body.filter(
    (node) => node.type === "FunctionDeclaration" && node.id?.name === contract.callee,
  ).length;
  let perRender = 0;
  fullAncestor(script, (node, _state, ancestors) => {
    if (node.type !== "FunctionExpression" || node.id?.name !== contract.callee) return;
    if (
      ancestors
        .slice(0, -1)
        .some(
          (ancestor) =>
            (ancestor.type === "FunctionDeclaration" || ancestor.type === "FunctionExpression") &&
            ancestor.id?.name === contract.owner,
        )
    )
      perRender += 1;
  });
  return { global, perRender };
}
export const annotationCases = [
  ["supported", "/*@__NOINLINE__*/", true],
  ["missing", "", false],
  ["malformed", "/*__NOINLINE__*/", false],
] as const;
export const evidencePath = process.env.KRR_CLASSIC_GENERATION_EVIDENCE_PATH;
