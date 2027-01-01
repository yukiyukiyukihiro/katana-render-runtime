import { parseSync } from "@swc/core";
import { z } from "zod";
import { astObject, browserAstNodes } from "./runtime-unused-origin-browser-program";
import { pageIdentifier } from "./runtime-unused-origin-compiler-expression";
import type { RawUnusedSource } from "./runtime-unused-origin-diagnostic-schema";
import {
  type SharedSvgPhysicalSource,
  sharedSvgCaptureRoute,
  sharedSvgSemanticSha256,
} from "./runtime-unused-origin-node-ast";
import { physicalUnusedSource } from "./runtime-unused-origin-physical-source";
export function methodPageParameter(owner: Record<string, unknown> | null) {
  if (!owner) throw new Error("page callback outside actual method");
  const fn = owner.type === "ClassMethod" ? astObject.parse(owner.function) : owner;
  const parameters = z.array(astObject).parse(fn.params);
  const page = parameters.find((parameter) => {
    const pattern = astObject.safeParse(parameter.pat);
    if (!pattern.success) return false;
    const annotation = astObject.safeParse(pattern.data.typeAnnotation);
    if (!annotation.success) return false;
    const type = astObject.safeParse(annotation.data.typeAnnotation);
    if (!type.success || type.data.type !== "TsTypeReference") return false;
    const name = astObject.safeParse(type.data.typeName);
    return name.success && name.data.type === "Identifier" && name.data.value === "PageHandle";
  });
  const selected = page ?? parameters[0];
  if (!selected) throw new Error("missing PageHandle method parameter");
  return astObject.parse(selected.pat);
}
const sharedSvgSelectedNodeSha256 = {
  baseHtml: "6f81b5858e184f1683a3f462f4cacb08610f0f576b9a250c373b311db8ec005f",
  rasterCaptureHtml: "b1f95211bdab98685fe00dc49eb2082282b180ef9d0aac19f0117b06c9e1bc1e",
} as const;
const sharedSvgTypeNodeSha256 = {
  BrowserLauncher: "917e723ef0f3bd4e2c000abec9a0480fe31fff40f3c8181c57c55351c1a94142",
  PlaywrightModule: "1174ef035b916fd60bbb72203df912cdaf3b927bde8c25ee921794a4ee112897",
  BrowserIdentityCDPSession: "3775ad04597e9aeeb8ef951210ffa61f63c5b98be355b4d0de2b363eaaf6f401",
  BrowserHandle: "a14f95523dc02dfd153afb297a83d79a889dcc34c51a0fe896447ccbbf8ea67b",
  PageHandle: "403345ef295e9a4869df2cafc3ed7061fe1951153ce5f9e14e29fdf259f1cf58",
  LocatorHandle: "4e643e91e1c0b876d67f12813c02dc1bd4f66cf810a2a3142309eca9edd6c756",
} as const;
function verifySharedSvgSelectedNodes(html: string, types: string) {
  const htmlModule = parseSync(html, { syntax: "typescript" });
  const htmlDeclarations = htmlModule.body
    .filter((statement) => statement.type === "ExportDeclaration")
    .map((statement) => astObject.parse(statement.declaration));
  const baseHtml = htmlDeclarations.filter(
    (declaration) =>
      declaration.type === "FunctionDeclaration" &&
      astObject.parse(declaration.identifier).value === "baseHtml",
  );
  const captureHtml = htmlDeclarations.filter(
    (declaration) =>
      declaration.type === "FunctionDeclaration" &&
      astObject.parse(declaration.identifier).value === "rasterCaptureHtml",
  );
  if (
    baseHtml.length !== 1 ||
    captureHtml.length !== 1 ||
    !baseHtml[0] ||
    !captureHtml[0] ||
    sharedSvgSemanticSha256(baseHtml[0]) !== sharedSvgSelectedNodeSha256.baseHtml ||
    sharedSvgSemanticSha256(captureHtml[0]) !== sharedSvgSelectedNodeSha256.rasterCaptureHtml
  )
    throw new Error("changed shared SVG raster HTML source nodes");

  const typeNodes = browserAstNodes(parseSync(types, { syntax: "typescript" }));
  for (const [name, sha256] of Object.entries(sharedSvgTypeNodeSha256)) {
    const selected = typeNodes.filter(
      ({ node }) =>
        node.type === "TsInterfaceDeclaration" && astObject.parse(node.id).value === name,
    );
    if (
      selected.length !== 1 ||
      !selected[0] ||
      sharedSvgSemanticSha256(selected[0].node) !== sha256
    )
      throw new Error(`changed shared SVG renderer ABI: ${name}`);
  }
}
export function pagePickEvaluateType(annotation: Record<string, unknown>) {
  const name = pageIdentifier.parse(annotation.typeName);
  const args = z.array(astObject).parse(astObject.parse(annotation.typeParams).params);
  if (name.value !== "Pick" || name.ctxt !== 1 || args.length !== 2)
    throw new Error("unknown PageHandle Pick binding");
  const first = args[0],
    second = args[1];
  if (
    !first ||
    !second ||
    first.type !== "TsTypeReference" ||
    second.type !== "TsLiteralType" ||
    astObject.parse(second.literal).value !== "evaluate"
  )
    throw new Error("unknown PageHandle Pick member");
  return pageIdentifier.parse(first.typeName);
}
export function sharedSvgPhysicalSources(
  raw: ReadonlyMap<string, RawUnusedSource>,
): SharedSvgPhysicalSource[] {
  const sources = sharedSvgCaptureRoute.map((binding, index) => {
    const source = raw.get(binding.sourcePath);
    if (
      !source ||
      (index !== 1 && index !== 3 && source.sha256 !== binding.sourceSha256) ||
      physicalUnusedSource(Buffer.from(source.code)).sha256 !== source.sha256
    )
      throw new Error(`changed/missing shared SVG consumer: ${binding.sourcePath}`);
    return {
      sourcePath: binding.sourcePath,
      sourceSha256: source.sha256,
      code: source.code,
      sha256: source.sha256,
    };
  });
  const raster = sources.find(
      ({ sourcePath }) => sourcePath === "scripts/mermaid/rasterize-svg-dir-raster-capture-html.ts",
    ),
    types = sources.find(
      ({ sourcePath }) => sourcePath === "scripts/mermaid/official-renderer-types.ts",
    );
  if (!raster || !types) throw new Error("missing shared SVG selected consumers");
  verifySharedSvgSelectedNodes(raster.code, types.code);
  return sources;
}
