import fs from "node:fs";
import path from "node:path";
import { RuntimeAssetCatalog, RuntimeAssetPaths } from "./runtime-asset-common";
import { writeNames } from "./runtime-package-asset-compressor-fixture-run-cli";

export function zenUmlFixture(root: string) {
  const zenumlArchive = path.join(
    root,
    "crates/katana-render-runtime/src/markdown/generated/zenuml-runtime-assets.bin.br",
  );
  const zenumlIndex = path.join(
    root,
    "crates/katana-render-runtime/src/markdown/generated/zenuml-runtime-assets-index.rs",
  );
  const drawioArchive = path.join(
    root,
    "crates/katana-render-runtime/src/markdown/drawio_renderer/generated/drawio-resources.bin.br",
  );
  const drawioIndex = path.join(
    root,
    "crates/katana-render-runtime/src/markdown/drawio_renderer/generated/drawio-resources-index.rs",
  );
  const drawioLicense = path.join(
    root,
    "crates/katana-render-runtime-assets/assets/licenses/drawio/LICENSE",
  );
  const mermaidCompressedPath = RuntimeAssetPaths.compressedAssetFile(
    RuntimeAssetCatalog.byKind("mermaid"),
  );
  const mermaidCompressed = path.join(root, mermaidCompressedPath);
  const zenumlCoreSource = RuntimeAssetPaths.assetFile(RuntimeAssetCatalog.byKind("zenuml-core"));
  const mermaidZenumlSource = RuntimeAssetPaths.assetFile(
    RuntimeAssetCatalog.byKind("mermaid-zenuml"),
  );
  writeNames(root, [
    zenumlCoreSource,
    mermaidZenumlSource,
    "crates/katana-render-runtime/src/markdown/drawio_renderer/generated/drawio-resources.bin.br",
    "crates/katana-render-runtime/src/markdown/drawio_renderer/generated/drawio-resources-index.rs",
    "crates/katana-render-runtime-assets/assets/licenses/drawio/LICENSE",
    mermaidCompressedPath,
  ]);
  const untouchedPaths = [drawioArchive, drawioIndex, drawioLicense, mermaidCompressed];
  const untouchedBefore = untouchedPaths.map((file) => fs.readFileSync(file));

  return { zenumlArchive, zenumlIndex, drawioArchive, untouchedPaths, untouchedBefore };
}
