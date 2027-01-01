import { expect, test } from "bun:test";
import fs from "node:fs";
import { fileURLToPath } from "node:url";
import { parseCompressionOptions } from "./runtime-package-asset-compressor";
import { registerDrawIoResourceArchive } from "./runtime-package-asset-compressor-cases-draw-io-resource-archive";
import { registerGeneratedRustPathInventory } from "./runtime-package-asset-compressor-cases-generated-rust-path-inventory";
import { zenUmlFixture } from "./runtime-package-asset-compressor-cases-zen-uml-cli-archive";
import { temporaryRoot } from "./runtime-package-asset-compressor-fixture-run-cli";

registerDrawIoResourceArchive();
registerGeneratedRustPathInventory();
async function runCompressorCli(root: string, args: string[]) {
  const cli = Bun.spawn(
    [
      process.execPath,
      "run",
      fileURLToPath(new URL("./runtime-package-asset-compressor.ts", import.meta.url)),
      ...args,
    ],
    { cwd: root, stdout: "pipe", stderr: "pipe" },
  );
  const [stdout, stderr, exitCode] = await Promise.all([
    new Response(cli.stdout).text(),
    new Response(cli.stderr).text(),
    cli.exited,
  ]);
  return { stdout, stderr, exitCode };
}

test("ZenUML限定CLIは専用archiveとindexだけを書き、引数異常を拒否する", async () => {
  expect(parseCompressionOptions(["--write", "--zenuml-only"])).toEqual({
    mode: "--write",
    scope: "zenuml-only",
  });
  expect(parseCompressionOptions(["--zenuml-only", "--check"])).toEqual({
    mode: "--check",
    scope: "zenuml-only",
  });
  expect(parseCompressionOptions(["--write"])).toEqual({ mode: "--write", scope: "all" });
  for (const args of [
    ["--write", "--zenuml-only", "--zenuml-only"],
    ["--write", "--unknown"],
    ["--write", "--check"],
    ["--zenuml-only"],
  ]) {
    expect(() => parseCompressionOptions(args)).toThrow(
      "Usage: runtime-package-asset-compressor.ts",
    );
  }

  const root = temporaryRoot();
  const { zenumlArchive, zenumlIndex, drawioArchive, untouchedPaths, untouchedBefore } =
    zenUmlFixture(root);
  const writeResult = await runCompressorCli(root, ["--write", "--zenuml-only"]);

  expect(writeResult.exitCode).toBe(0);
  expect(fs.existsSync(zenumlArchive)).toBe(true);
  expect(fs.existsSync(zenumlIndex)).toBe(true);
  expect(untouchedPaths.map((file) => fs.readFileSync(file))).toEqual(untouchedBefore);
  expect((await runCompressorCli(root, ["--zenuml-only", "--check"])).exitCode).toBe(0);
  fs.writeFileSync(drawioArchive, "changed outside selected scope");
  expect((await runCompressorCli(root, ["--check", "--zenuml-only"])).exitCode).toBe(0);
});
