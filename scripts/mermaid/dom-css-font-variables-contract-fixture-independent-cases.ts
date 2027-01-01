import { readFileSync } from "node:fs";
import path from "node:path";
import { createContext, runInContext } from "node:vm";
import { MermaidRuntimeBundleDefinition } from "#mermaid/runtime_definition";
import { RuntimeFragmentLoader } from "../runtime-bundles/runtime-fragment-loader";
export const root = path.resolve(import.meta.dir, "../..");
export const definition = MermaidRuntimeBundleDefinition.create();
const currentRuntime = new RuntimeFragmentLoader(root).loadDefinition(definition);
const cssLibraryBindings = [
  "katanaParseCssDeclarations",
  "katanaCssVariableReferences",
  "katanaSubstituteCssVariables",
  "katanaValidCssFontFamily",
  "katanaCssWideKeyword",
];
export function runtimeContext() {
  const bundle = new URL(
    "../../crates/katana-render-runtime/src/markdown/diagram_runtime/generated/mermaid-runtime.min.js",
    import.meta.url,
  );
  const libraryContext = createContext({});
  runInContext(readFileSync(bundle, "utf8"), libraryContext);
  const libraries: Record<string, unknown> = {};
  for (const name of cssLibraryBindings) {
    const value: unknown = runInContext(name, libraryContext);
    if (typeof value !== "function") throw new TypeError(`CSS library binding is missing: ${name}`);
    libraries[name] = value;
  }
  // 既存bundleはCSS library境界だけに使い、DOMとresolverは現canonical raw sourceを評価する。
  const context = createContext(libraries);
  runInContext(currentRuntime, context);
  return context;
}
export function probe<T>(script: string): T {
  return runInContext(`(() => { ${script} })()`, runtimeContext()) as T;
}
export const independentCases: [string, string, string, string][] = [
  [
    "invalid-custom-var-grammar-inherits-parent",
    "--family:var(not-custom);font-family:var(--family,serif)",
    "--family:Noto Sans;font-family:Noto Sans",
    "Noto Sans",
  ],
  [
    "invalid-custom-var-grammar-retains-prior-valid",
    "--family:Noto Sans;--family:var(not-custom);font-family:var(--family,serif)",
    "font-family:monospace",
    "Noto Sans",
  ],
  [
    "escaped-leading-dashes-in-reference",
    "--family:Noto Sans;font-family:var(\\2d \\2d family,serif)",
    "font-family:monospace",
    "Noto Sans",
  ],
  [
    "escaped-leading-dashes-in-declaration",
    "\\2d \\2d Family:Noto Sans;font-family:var(--Family,serif)",
    "font-family:monospace",
    "Noto Sans",
  ],
  [
    "escaped-custom-css-wide-initial",
    "--family:\\69 nitial;font-family:var(--family,serif)",
    "--family:Noto Sans;font-family:Noto Sans",
    "serif",
  ],
  [
    "escaped-fallback-css-wide-inherit",
    "font-family:var(--missing,\\69 nherit)",
    "font-family:Noto Sans",
    "Noto Sans",
  ],
  [
    "empty-fallback-before-family",
    "font-family:var(--missing,) Noto Sans",
    "font-family:monospace",
    "Noto Sans",
  ],
  [
    "sibling-identifier-token-boundary",
    "--a:Noto;--b:Sans;font-family:var(--a)var(--b)",
    "font-family:monospace",
    "Noto Sans",
  ],
  [
    "fallback-token-boundary",
    "font-family:var(--missing,Noto Sans,serif)",
    "font-family:monospace",
    "Noto Sans,serif",
  ],
];
