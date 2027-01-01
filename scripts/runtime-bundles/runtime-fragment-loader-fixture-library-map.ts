import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { type RawSourceMap, SourceMapConsumer } from "source-map-js";
import { z } from "zod";
import { RuntimeBundleDefinition, type RuntimeFragmentTransform } from "#shared/runtime_bundle";
import { runtimeBundleDefinitions } from "./runtime-bundle-definitions";
import { RuntimeFragmentLoader } from "./runtime-fragment-loader";

const root = path.resolve(import.meta.dir, "../..");
export const loader = new RuntimeFragmentLoader(root);
export const fixtureDirectory = fs.mkdtempSync(path.join(os.tmpdir(), "runtime-provenance-"));
let fixtureIndex = 0;
export function fixture(
  source: string,
  transform: RuntimeFragmentTransform = "verbatim",
  entrypoint = "",
) {
  const sourcePath = `fragment-${fixtureIndex++}.js`;
  fs.writeFileSync(path.join(fixtureDirectory, sourcePath), source);
  const definition = new RuntimeBundleDefinition(
    "drawio",
    "test.js",
    [{ label: "fixture.js", sourcePath, transform }],
    entrypoint,
  );
  const sourceLoader = new RuntimeFragmentLoader(fixtureDirectory);
  return {
    definition,
    sourcePath,
    sourceLoader,
    result: sourceLoader.loadDefinitionWithProvenance(definition),
  };
}
export function libraryMap(map: string): SourceMapConsumer {
  // V3実値を検査し、外部宣言だけのversion:string/null不整合に境界を閉じる。
  const schema = z.object({
    version: z.literal(3),
    sources: z.array(z.string()),
    names: z.array(z.string()),
    mappings: z.string(),
    sourcesContent: z.array(z.string().nullable()).optional(),
    file: z.string().optional(),
    sourceRoot: z.string().optional(),
  });
  const value: unknown = JSON.parse(map);
  return new SourceMapConsumer(schema.parse(value) as unknown as RawSourceMap);
}
export const definitions = runtimeBundleDefinitions();
export const transformCases = [
  ["drawio-runtime-adapter-without-installer", "katanaInstallDrawioRuntimeAdapter();"],
  ["drawio-render-without-auto-call", "katanaRenderDrawioSvg();"],
] as const;
