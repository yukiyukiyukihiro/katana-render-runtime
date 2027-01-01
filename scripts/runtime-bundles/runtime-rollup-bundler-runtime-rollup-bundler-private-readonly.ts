import type { OutputChunk } from "rollup";
import type { RuntimeBundleDefinition } from "#shared/runtime_bundle";
import type {
  ClassicGenerationMappedSource,
  ClassicGenerationObserver,
  ClassicRollupGeneration,
} from "./runtime-bundle-types";
import { RuntimeFragmentLoader } from "./runtime-fragment-loader";
import {
  createRollupBuild,
  iifeName,
  inspectionPlugin,
  minifyFinal,
  outputCode,
} from "./runtime-rollup-bundler-build";
import type {
  ClassicGenerationPending,
  MinifyObservation,
  RuntimeRollupInspection,
  RuntimeRollupInspectionArtifacts,
  RuntimeRollupModuleInspection,
} from "./runtime-rollup-bundler-chunk-inspection";
import { virtualEntryId } from "./runtime-rollup-bundler-minify-bundle-source";
export class RuntimeRollupBundler {
  private readonly fragments: RuntimeFragmentLoader;

  constructor(private readonly root: string) {
    this.fragments = new RuntimeFragmentLoader(root);
  }

  async bundle(
    definition: RuntimeBundleDefinition,
    observer?: ClassicGenerationObserver,
  ): Promise<string> {
    if (observer && definition.bundledEntryPath !== null)
      throw new Error("classic evidence cannot describe a module bundle");
    const generation: ClassicGenerationPending | undefined = observer
      ? { name: definition.name }
      : undefined;
    const bundle = await createRollupBuild(
      this.root,
      this.fragments,
      definition,
      undefined,
      generation,
    );
    let body: string;
    try {
      const result = await bundle.generate({
        format: "iife",
        name: iifeName(definition),
        dir: this.root,
        sourcemap: generation ? "hidden" : false,
        strict: false,
      });
      const rollupCode = outputCode(definition, result.output);
      let observation: MinifyObservation | undefined;
      if (generation) {
        const chunk = result.output.find((item): item is OutputChunk => item.type === "chunk");
        if (!chunk?.map) throw new Error("classic Rollup map missing");
        const { classicGenerationSource } = await import("./runtime-classic-generation");
        generation.rollup = classicGenerationSource(
          rollupCode,
          chunk.map.toString(),
        ) as ClassicGenerationMappedSource;
        observation = {
          content: chunk.map.toString(),
          receive: (source) => {
            generation.final = source;
          },
        };
      }
      const code = await minifyFinal(definition, rollupCode, observation);
      body = code.replace(/\r\n/g, "\n").trimEnd();
    } finally {
      await bundle.close();
    }
    if (observer && generation) {
      const { verifyClassicRollupGeneration } = await import("./runtime-classic-generation");
      observer(verifyClassicRollupGeneration(generation as ClassicRollupGeneration));
    }
    return body;
  }

  async inspect(definition: RuntimeBundleDefinition): Promise<RuntimeRollupInspection> {
    const modules: RuntimeRollupModuleInspection[] = [];
    const artifacts: RuntimeRollupInspectionArtifacts = { chunk: null, sourceMapAsset: null };
    const bundle = await createRollupBuild(
      this.root,
      this.fragments,
      definition,
      inspectionPlugin(modules, artifacts),
    );
    try {
      await bundle.generate({
        format: "iife",
        name: iifeName(definition),
        dir: this.root,
        sourcemap: true,
        strict: false,
      });
      if (artifacts.chunk === null || artifacts.sourceMapAsset === null)
        throw new Error(`Runtime bundle inspection output is incomplete: ${definition.name}`);
      return {
        input: virtualEntryId(definition),
        modules,
        output: artifacts.chunk,
        sourceMapAsset: artifacts.sourceMapAsset,
      };
    } finally {
      await bundle.close();
    }
  }
}
