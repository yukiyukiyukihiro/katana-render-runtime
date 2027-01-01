import { expect, test } from "bun:test";
import { buildDrawioAristaResourceArchive } from "./arista-resource-archive";
import { publishedAssetChecksum, publishedAssetSources } from "./published-asset";
import { RuntimeAssetCatalog } from "./runtime-asset-common";

test("all catalog assets match the installed renderer releases", () => {
  const sources = publishedAssetSources();
  const definitions = RuntimeAssetCatalog.all();
  expect(definitions).toHaveLength(6);
  for (const definition of definitions) {
    expect(publishedAssetChecksum(definition, definition.version, sources)).toBe(
      definition.checksum,
    );
  }
});

test("unpublished versions and malformed owner declarations fail before download", () => {
  const asset = RuntimeAssetCatalog.byKind("plantuml");
  const owner = "katana-render-plantuml";
  const source = [
    `pub const ${asset.rustVersionConst}: &str = "${asset.version}";`,
    `pub const ${asset.rustChecksumConst}: &str =\n    "${asset.checksum}";`,
    `pub const ${asset.rustDownloadConst}: &str = "${asset.releasePageUrl(asset.version)}";`,
  ].join("\n");
  const read = (input: string, version = asset.version) =>
    publishedAssetChecksum(asset, version, new Map([[owner, input]]));
  expect(read(source)).toBe(asset.checksum);
  expect(() => read(source, "0.0.0")).toThrow("Publish and adopt");
  expect(() => read(source.replace(asset.checksum, "invalid"))).toThrow("Invalid checksum");
  expect(() => read(source.replace(asset.releasePageUrl(asset.version), "other"))).toThrow("URL");
  expect(() => read(`${source}\n${source}`)).toThrow("ambiguous");
  expect(() => read("")).toThrow("Missing published owner");
  expect(() => read(source.replace(asset.rustVersionConst, "X"))).toThrow("Missing or ambiguous");
});

test("Arista rebuild preserves the owner's bytes and rejects a different raster or SVG", async () => {
  const black =
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAEElEQVR4AQEFAPr/AAAAAP8BBAEAeX5eMQAAAABJRU5ErkJggg==";
  const red =
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAEElEQVR4AQEFAPr/AP8AAP8FAAH/+lyI0QAAAABJRU5ErkJggg==";
  const resource = (png: string, width = 1) => ({
    path: "drawio-libs/libs/arista/router.svg",
    bytes: Buffer.from(`<svg width="${width}"><image href="data:image/png;base64,${png}"/></svg>`),
  });
  const owner = await buildDrawioAristaResourceArchive([resource(black)]);
  expect(await buildDrawioAristaResourceArchive([resource(black)], owner)).toEqual(owner);
  await expect(buildDrawioAristaResourceArchive([resource(red)], owner)).rejects.toThrow(
    "lossless",
  );
  await expect(buildDrawioAristaResourceArchive([resource(black, 2)], owner)).rejects.toThrow(
    "SVG differs",
  );
  const broken = { ...owner, indexSource: owner.indexSource.replace(", 0,", ", 1,") };
  await expect(buildDrawioAristaResourceArchive([resource(black)], broken)).rejects.toThrow(
    "index entry",
  );
  const stale = { ...owner, indexSource: owner.indexSource.replace("usize = ", "usize = 1") };
  await expect(buildDrawioAristaResourceArchive([resource(black)], stale)).rejects.toThrow(
    "archive differs",
  );
});
