import { afterEach, expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { brotliDecompressSync } from "node:zlib";
import { RuntimeAssetCatalog } from "./runtime-asset-common";
import {
  buildDrawioAristaResourceArchive,
  buildDrawioResourceArchive,
  buildZenumlRuntimeAssetArchive,
  compressRuntimePackageAsset,
  syncDrawioLicenseFromVendor,
} from "./runtime-package-asset-compressor";
import { temporaryRoot, temporaryRoots } from "./runtime-package-asset-compressor-fixture-run-cli";
export function registerDrawIoResourceArchive(): void {
  test("Arista archive rejects an empty inventory and preserves lossless PNG pixels", async () => {
    await expect(buildDrawioAristaResourceArchive([])).rejects.toThrow("archive is empty");
    const source = Buffer.from(
      '<svg><image href="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAEElEQVR4AQEFAPr/AAAAAAAABQABZHiVOAAAAABJRU5ErkJggg=="/></svg>',
    );
    const path = "drawio-libs/libs/arista/example.svg";
    const archive = await buildDrawioAristaResourceArchive([{ path, bytes: source }]);
    const output = brotliDecompressSync(archive.compressedBytes).toString("utf8");
    expect(output).toContain("data:image/webp;base64,");
    expect(archive.indexSource).toContain(`("${path}", 0, ${Buffer.byteLength(output)})`);
    expect(source.toString()).toContain("data:image/png;base64,");
  });
  afterEach(() => {
    for (const root of temporaryRoots.splice(0)) fs.rmSync(root, { recursive: true, force: true });
  });
  test("配布用圧縮資産は決定的かつ元バイト列へ復元できる", () => {
    const source = Buffer.from("const runtimeAsset = '刀'.repeat(1024);\n", "utf8");

    const first = compressRuntimePackageAsset(source);
    const second = compressRuntimePackageAsset(source);

    expect(first.equals(second)).toBe(true);
    expect(brotliDecompressSync(first).equals(source)).toBe(true);
  });
  test("Draw.io package license はvendor原文へ同期し、欠落と不一致を拒否する", () => {
    const root = temporaryRoot();
    const drawio = RuntimeAssetCatalog.byKind("drawio");
    const vendorLicense = path.join(
      root,
      `crates/katana-render-runtime/vendor/drawio/${drawio.version}/LICENSE`,
    );
    const packageLicense = path.join(
      root,
      "crates/katana-render-runtime-assets/assets/licenses/drawio/LICENSE",
    );
    fs.mkdirSync(path.dirname(vendorLicense), { recursive: true });
    fs.writeFileSync(vendorLicense, "official license bytes\n");

    syncDrawioLicenseFromVendor(root, "--write");
    expect(fs.readFileSync(packageLicense).equals(fs.readFileSync(vendorLicense))).toBe(true);
    expect(() => syncDrawioLicenseFromVendor(root, "--check")).not.toThrow();

    fs.writeFileSync(packageLicense, "stale license bytes\n");
    expect(() => syncDrawioLicenseFromVendor(root, "--check")).toThrow(
      "Draw.io package license is missing or differs from vendor source",
    );
    fs.rmSync(packageLicense);
    expect(() => syncDrawioLicenseFromVendor(root, "--check")).toThrow(
      "Draw.io package license is missing or differs from vendor source",
    );
  });
  test("ZenUML runtime assets は共通archive内のoffsetとlengthを生成する", () => {
    const archive = buildZenumlRuntimeAssetArchive([
      { kind: "mermaid-zenuml", bytes: Buffer.from("PLUGIN") },
      { kind: "zenuml-core", bytes: Buffer.from("CORE") },
    ]);

    expect(brotliDecompressSync(archive.compressedBytes).toString()).toBe("COREPLUGIN");
    expect(archive.indexSource).toContain("ZENUML_CORE_ASSET_OFFSET: usize = 0");
    expect(archive.indexSource).toContain("ZENUML_CORE_ASSET_LENGTH: usize = 4");
    expect(archive.indexSource.match(/#\[cfg\(test\)\]/g)).toHaveLength(2);
    expect(archive.indexSource).toContain("MERMAID_ZENUML_ASSET_OFFSET: usize = 4");
    expect(archive.indexSource).toContain("MERMAID_ZENUML_ASSET_LENGTH: usize = 6");
  });
  test("Draw.io resource archive はgroupごとに独立圧縮しRust indexを生成する", () => {
    const archive = buildDrawioResourceArchive([
      { path: "z/file.svg", bytes: Buffer.from("Z") },
      { path: "a/file.xml", bytes: Buffer.from("ABC") },
    ]);

    const [firstGroupInfo, secondGroupInfo] = archive.groups;
    if (firstGroupInfo === undefined || secondGroupInfo === undefined) {
      throw new Error("expected two Draw.io archive groups");
    }
    expect(firstGroupInfo.name).toBe("a");
    expect(secondGroupInfo.name).toBe("z");
    const firstGroup = archive.compressedBytes.subarray(
      firstGroupInfo.compressedStart,
      firstGroupInfo.compressedStart + firstGroupInfo.compressedLength,
    );
    const secondGroup = archive.compressedBytes.subarray(
      secondGroupInfo.compressedStart,
      secondGroupInfo.compressedStart + secondGroupInfo.compressedLength,
    );
    expect(brotliDecompressSync(firstGroup).toString()).toBe("ABC");
    expect(brotliDecompressSync(secondGroup).toString()).toBe("Z");
    expect(archive.indexSources).toHaveLength(2);
    expect(archive.indexSources.map((it) => it.fileName)).toEqual([
      "drawio-resources-a-index.rs",
      "drawio-resources-z-index.rs",
    ]);
    expect(archive.indexSources.at(0)?.source).toContain('("a/file.xml", 0, 3)');
    expect(archive.indexSources.at(1)?.source).toContain('("z/file.svg", 0, 1)');
    expect(archive.indexSource).toContain("compressed_start: 0");
    expect(archive.indexSource).toContain("uncompressed_length: 3");
    expect(archive.indexSource).toContain("DRAWIO_RESOURCE_ARCHIVE_GROUPS");
  });
}
