import { expect, test } from "bun:test";
import path from "node:path";
import { brotliDecompressSync } from "node:zlib";
import { RuntimeAssetCatalog, RuntimeAssetPaths } from "./runtime-asset-common";
import {
  buildDrawioResourceArchive,
  generatedRuntimeRustAssetInputPaths,
  generatedRuntimeRustAssetPaths,
} from "./runtime-package-asset-compressor";
import { temporaryRoot, writeNames } from "./runtime-package-asset-compressor-fixture-run-cli";
export function registerGeneratedRustPathInventory(): void {
  test("Draw.io stencil resources は旧flatten順を維持しdirect・basic・nestedを別groupで展開する", () => {
    const archive = buildDrawioResourceArchive([
      { path: "stencils/aws4.xml", bytes: Buffer.from("AWS4") },
      { path: "stencils/basic.xml", bytes: Buffer.from("BASIC") },
      { path: "stencils/bpmn.xml", bytes: Buffer.from("BPMN") },
      { path: "stencils/archimate/archimate.xml", bytes: Buffer.from("NESTED") },
    ]);

    expect(archive.indexSources.map((source) => source.fileName)).toEqual([
      "drawio-resources-stencils-archimate-index.rs",
      "drawio-resources-stencils-aws4-index.rs",
      "drawio-resources-stencils-bpmn-index.rs",
      "drawio-resources-stencils-basic-index.rs",
    ]);
    expect(
      archive.groups.map((group) => ({
        name: group.name,
        uncompressedLength: group.uncompressedLength,
        bytes: brotliDecompressSync(
          archive.compressedBytes.subarray(
            group.compressedStart,
            group.compressedStart + group.compressedLength,
          ),
        ).toString(),
      })),
    ).toEqual([
      { name: "stencils-archimate", uncompressedLength: 6, bytes: "NESTED" },
      { name: "stencils-aws4", uncompressedLength: 4, bytes: "AWS4" },
      { name: "stencils-bpmn", uncompressedLength: 4, bytes: "BPMN" },
      { name: "stencils-basic", uncompressedLength: 5, bytes: "BASIC" },
    ]);
  });
  test("generated Rust path inventory includes the separate Arista archive and excludes unrelated libraries", () => {
    const root = temporaryRoot();
    const resourceRoot = path.join(
      root,
      "crates/katana-render-runtime/src/markdown/drawio_renderer/js_runtime/resources",
    );
    writeNames(resourceRoot, [
      "icons/one.svg",
      "icons/two.svg",
      "stencils/aws4.xml",
      "stencils/archimate/archimate.xml",
      "drawio-libs/ignored.js",
      "drawio-libs/libs/arista/one.svg",
      "drawio-resource-manifest.json",
    ]);

    expect(generatedRuntimeRustAssetPaths(root)).toEqual([
      "crates/katana-render-runtime-assets/src/drawio_arista_resources_index.rs",
      "crates/katana-render-runtime/src/markdown/drawio_renderer/generated/drawio-resources-icons-index.rs",
      "crates/katana-render-runtime/src/markdown/drawio_renderer/generated/drawio-resources-index.rs",
      "crates/katana-render-runtime/src/markdown/drawio_renderer/generated/drawio-resources-stencils-archimate-index.rs",
      "crates/katana-render-runtime/src/markdown/drawio_renderer/generated/drawio-resources-stencils-aws4-index.rs",
      "crates/katana-render-runtime/src/markdown/generated/zenuml-runtime-assets-index.rs",
    ]);
    expect(generatedRuntimeRustAssetInputPaths(root)).toEqual([
      "crates/katana-render-runtime/src/markdown/drawio_renderer/js_runtime/resources/drawio-libs/libs/arista/one.svg",
      "crates/katana-render-runtime/src/markdown/drawio_renderer/js_runtime/resources/icons/one.svg",
      "crates/katana-render-runtime/src/markdown/drawio_renderer/js_runtime/resources/icons/two.svg",
      "crates/katana-render-runtime/src/markdown/drawio_renderer/js_runtime/resources/stencils/archimate/archimate.xml",
      "crates/katana-render-runtime/src/markdown/drawio_renderer/js_runtime/resources/stencils/aws4.xml",
      "crates/katana-render-runtime/vendor/mermaid-zenuml/1.0.1/mermaid-zenuml.min.js",
      RuntimeAssetPaths.assetFile(RuntimeAssetCatalog.byKind("zenuml-core"))
        .split(path.sep)
        .join("/"),
    ]);
  });
}
