import commonjs from "@rollup/plugin-commonjs";
import { nodeResolve } from "@rollup/plugin-node-resolve";
import swc from "@rollup/plugin-swc";
import {
  type OutputBundle,
  type OutputChunk,
  type Plugin,
  type RollupBuild,
  type RollupLog,
  type RollupOutput,
  rollup,
} from "rollup";
import type { RuntimeBundleDefinition } from "#shared/runtime_bundle";
import type { RuntimeFragmentLoader } from "./runtime-fragment-loader";
import {
  type ClassicGenerationPending,
  captureInspectionOutput,
  collectInspectionModules,
  type MinifyObservation,
  type RuntimeRollupInspectionArtifacts,
  type RuntimeRollupModuleInspection,
} from "./runtime-rollup-bundler-chunk-inspection";
import { entryModule, virtualEntryPlugin } from "./runtime-rollup-bundler-entry-module";
import { minifyBundleSource, virtualEntryId } from "./runtime-rollup-bundler-minify-bundle-source";
export async function createRollupBuild(
  ctxRoot: string,
  ctxFragments: RuntimeFragmentLoader,
  definition: RuntimeBundleDefinition,
  inspectionPlugin?: Plugin,
  generation?: ClassicGenerationPending,
): Promise<RollupBuild> {
  const input = generation
    ? `krr-classic-generated-wrapper:${definition.name}.js`
    : virtualEntryId(definition);
  const source = await entryModule(ctxRoot, ctxFragments, definition, generation);
  const wrapperMap = generation
    ? new (await import("magic-string")).default(source)
        .generateMap({
          source: `@classic-generated-wrapper/${definition.name}.js`,
          hires: true,
          includeContent: true,
        })
        .toString()
    : undefined;
  return rollup({
    input,
    plugins: [
      virtualEntryPlugin(input, source, wrapperMap),
      commonjs(),
      nodeResolve({
        browser: true,
        extensions: [".mjs", ".js", ".json", ".node", ".ts"],
        preferBuiltins: false,
      }),
      swc({
        include: ["**/*.ts"],
        swc: {
          jsc: {
            parser: {
              syntax: "typescript",
            },
            target: "es2024",
          },
          module: {
            type: "es6",
          },
        },
      }),
      ...(inspectionPlugin === undefined ? [] : [inspectionPlugin]),
    ],
    onwarn: (warning, warn) => handleWarning(warning, warn),
  });
}
export function inspectionPlugin(
  modules: RuntimeRollupModuleInspection[],
  artifacts: RuntimeRollupInspectionArtifacts,
): Plugin {
  return {
    name: "krr-runtime-bundle-inspection",
    generateBundle(_options, outputBundle: OutputBundle) {
      collectInspectionModules(this, modules);
      captureInspectionOutput(outputBundle, artifacts);
    },
  };
}
export function outputCode(
  definition: RuntimeBundleDefinition,
  output: RollupOutput["output"],
): string {
  const chunk = output.find((item): item is OutputChunk => item.type === "chunk");
  if (chunk === undefined) {
    throw new Error(`Runtime bundle output is missing: ${definition.name}`);
  }
  return chunk.code;
}
export async function minifyFinal(
  definition: RuntimeBundleDefinition,
  code: string,
  observation?: MinifyObservation,
): Promise<string> {
  return minifyBundleSource(definition, code, true, observation);
}
export function iifeName(definition: RuntimeBundleDefinition): string {
  if (definition.name === "mermaid") {
    return "KatanaMermaidRuntimeBundle";
  }
  if (definition.name === "drawio") {
    return "KatanaDrawioRuntimeBundle";
  }
  if (definition.name === "zenuml") {
    return "KatanaZenumlRuntimeBundle";
  }
  return "KatanaMathJaxRuntimeBundle";
}
function handleWarning(warning: RollupLog, warn: (warning: RollupLog) => void): void {
  if (warning.code === "MODULE_LEVEL_DIRECTIVE") {
    return;
  }
  if (isMathJaxModuleWarning(warning)) {
    return;
  }
  warn(warning);
}
function isMathJaxModuleWarning(warning: RollupLog): boolean {
  const id = warning.id;
  if (warning.code === "THIS_IS_UNDEFINED" && id !== undefined) {
    return id.includes("node_modules/@mathjax/src/");
  }
  const ids = warning.ids;
  if (warning.code === "CIRCULAR_DEPENDENCY" && Array.isArray(ids)) {
    return ids.every((entry) => entry.includes("node_modules/@mathjax/src/"));
  }
  return false;
}
