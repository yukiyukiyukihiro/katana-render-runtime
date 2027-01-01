import { createRequire } from "node:module";
import path from "node:path";
import type { Plugin } from "rollup";
import type { RuntimeBundleDefinition } from "#shared/runtime_bundle";
import type { RuntimeFragmentLoader } from "./runtime-fragment-loader";
import type {
  ClassicGenerationPending,
  MinifyObservation,
} from "./runtime-rollup-bundler-chunk-inspection";
import { minifyScript } from "./runtime-rollup-bundler-minify-bundle-source";
export async function entryModule(
  ctxRoot: string,
  ctxFragments: RuntimeFragmentLoader,
  definition: RuntimeBundleDefinition,
  generation?: ClassicGenerationPending,
): Promise<string> {
  if (definition.bundledEntryPath !== null) {
    const absolutePath = path.join(ctxRoot, definition.bundledEntryPath);
    return `import ${JSON.stringify(absolutePath)};`;
  }
  let normalized: string;
  let observation: MinifyObservation | undefined;
  if (generation) {
    const provenance = ctxFragments.loadDefinitionWithProvenance(definition);
    const { classicGenerationSource } = await import("./runtime-classic-generation");
    normalized = provenance.code;
    generation.normalized = classicGenerationSource(normalized);
    generation.normalizedProvenance = JSON.stringify(provenance);
    observation = {
      receive: (source) => {
        generation.inner = source;
      },
    };
  } else normalized = ctxFragments.loadDefinition(definition);
  const script = await minifyScript(definition, normalized, observation);
  const wrapper = [
    'import parseCss from "css-tree/parser";',
    'import generateCss from "css-tree/generator";',
    'import walkCss from "css-tree/walker";',
    `import { installCssVariables, decodeCssIdentifier, cssVariableReferences } from ${JSON.stringify(path.join(ctxRoot, "scripts/runtime-bundles/runtime-css-variables.js"))};`,
    `installCssVariables(${JSON.stringify(fontFamilySyntax())});`,
    `const parseDeclarations = (() => {`,
    `  const cache = new Map();`,
    `  const capacity = 256;`,
    `  return (source) => {`,
    `    const cached = cache.get(source);`,
    `    if (cached !== undefined) {`,
    `      cache.delete(source);`,
    `      cache.set(source, cached);`,
    `      return cached;`,
    `    }`,
    `    const ast = parseCss(source, { context: "declarationList", parseValue: true, parseCustomProperty: true });`,
    `    walkCss(ast, { visit: "Comment", enter(node, item, list) { if (item && list) list.remove(item); } });`,
    `    const rows = [];`,
    `    ast.children.forEach((node) => {`,
    `      if (node.type !== "Declaration") return;`,
    `      const property = decodeCssIdentifier(node.property);`,
    `      const name = property.startsWith("--") ? property : property.toLowerCase();`,
    `      const value = generateCss(node.value);`,
    `      if ((/var\\s*\\(/i.test(value) || value.includes(String.fromCharCode(92))) && cssVariableReferences(value) === undefined) return;`,
    `      rows.push(Object.freeze({ name, value, priority: node.important ? "important" : "" }));`,
    `    });`,
    `    const result = Object.freeze(rows);`,
    `    cache.set(source, result);`,
    `    if (cache.size > capacity) cache.delete(cache.keys().next().value);`,
    `    return result;`,
    `  };`,
    `})();`,
    `globalThis.katanaParseCssDeclarations = parseDeclarations;`,
    `globalThis.eval(${JSON.stringify(script)});`,
  ].join("\n");
  if (generation) {
    const { classicGenerationSource } = await import("./runtime-classic-generation");
    generation.wrapper = classicGenerationSource(wrapper);
  }
  return wrapper;
}
function fontFamilySyntax(): {
  generic: boolean;
  properties: Record<string, string>;
  types: Record<string, string>;
} {
  const requireCss = createRequire(import.meta.url);
  const definitions = requireCss("css-tree/definition-syntax-data") as {
    properties: Record<string, string>;
    types: Record<string, string>;
  };
  type SyntaxNode =
    | {
        type: "Type" | "Property" | "Keyword" | "AtKeyword" | "Function";
        name: string;
      }
    | { type: "String" | "Token" | "Comma" }
    | { type: "Group"; terms: SyntaxNode[] }
    | { type: "Multiplier" | "Boolean"; term: SyntaxNode };
  const definitionSyntax = requireCss("css-tree/definition-syntax") as {
    parse(source: string): SyntaxNode;
    walk(ast: SyntaxNode, visit: (node: SyntaxNode) => void): void;
  };
  const properties: Record<string, string> = {};
  const types: Record<string, string> = {};
  const collect = (kind: "Property" | "Type", name: string): void => {
    const target = kind === "Property" ? properties : types;
    const source = (kind === "Property" ? definitions.properties : definitions.types)[name];
    if (source === undefined || target[name] !== undefined) return;
    target[name] = source;
    definitionSyntax.walk(definitionSyntax.parse(source), (node) => {
      if (node.type === "Type" || node.type === "Property") collect(node.type, node.name);
    });
  };
  collect("Property", "font-family");
  if (properties["font-family"] === undefined) throw new Error("CSS font-family syntax is missing");
  return { generic: true, properties, types };
}
export function virtualEntryPlugin(input: string, source: string, map?: string): Plugin {
  return {
    name: "krr-runtime-bundle-entry",
    resolveId(id) {
      if (id === input) {
        return input;
      }
      return null;
    },
    load(id) {
      if (id === input) {
        return map === undefined ? source : { code: source, map };
      }
      return null;
    },
  };
}
