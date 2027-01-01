import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
export type JsonObject = { [key: string]: JsonValue };
const destinations = [
  "ch1",
  "s11",
  "s12",
  "s13",
  "s14",
  "s15",
  "ch2",
  "s21",
  "s22",
  "s23",
  "s24",
  "s25",
  "s26",
  "s27",
  "s28",
  "changelog",
];
export function fixture(heightOverride?: number): {
  root: string;
  binary: string;
  args: string[];
  cleanup: () => void;
} {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "krr-toc-evidence-"));
  const source = path.join(root, "source.html");
  fs.writeFileSync(source, "<!doctype html><title>fixture</title>");
  const binary = process.execPath;
  const binarySha = sha256File(binary);
  for (const [width, defaultHeight] of [
    [1280, 900],
    [960, 720],
    [620, 900],
  ] as const) {
    const height = heightOverride ?? defaultHeight;
    const krrDirectory = path.join(root, `krr-${width}`);
    const chromeDirectory = path.join(root, `chrome-${width}`);
    const png = path.join(root, `${width}x${height}.png`);
    const image = Bun.spawnSync(["magick", "-size", `${width}x${height}`, "xc:white", png]);
    if (image.exitCode !== 0) throw new Error("failed to create fixture PNG");
    fs.mkdirSync(krrDirectory, { recursive: true });
    fs.mkdirSync(chromeDirectory, { recursive: true });
    const krrEntries = destinations.map((destination) => ({
      destination,
      capturePath: png,
      executionNonce: `nonce-${width}`,
      scrollY: 0,
      targetTop: 0,
      targetHeight: 20,
      targetVisible: true,
      pointer: { x: 1, y: 1 },
    }));
    const chromeEntries = destinations.map((destination) => ({
      href: `#${destination}`,
      targetId: destination,
      actualScrollY: 0,
      requestedScrollY: 0,
      targetTop: 0,
      targetVisible: true,
      capturePath: png,
    }));
    fs.writeFileSync(
      path.join(krrDirectory, "toc-report.json"),
      JSON.stringify({
        htmlSha256: sha256File(source),
        executionNonce: `nonce-${width}`,
        viewport: { width, height, scale: 1 },
        entries: krrEntries,
      }),
    );
    fs.writeFileSync(
      path.join(chromeDirectory, "scroll-coverage.json"),
      JSON.stringify({
        htmlPath: source,
        htmlSha256: sha256File(source),
        viewport: { width, height, scale: 1 },
        toc: chromeEntries,
      }),
    );
  }
  const manifest = path.join(root, "manifest.json");
  fs.writeFileSync(
    manifest,
    JSON.stringify({
      kind: "toc_pointer_diagnostic",
      source_html_sha256: sha256File(source),
      runtime_binary: { path: binary, sha256: binarySha },
      cases: [1280, 960, 620].map((width) => {
        const report = path.join(root, `krr-${width}`, "toc-report.json");
        return { report, report_sha256: sha256File(report), entries: 16 };
      }),
    }),
  );
  return {
    root,
    binary,
    args: [
      "--krr-root",
      root,
      "--chrome-root",
      root,
      "--krr-prefix",
      "krr",
      "--chrome-prefix",
      "chrome",
      "--binary-sha256",
      binarySha,
      "--binary-path",
      binary,
      "--manifest",
      manifest,
      "--output",
      path.join(root, "result.json"),
    ],
    cleanup: () => fs.rmSync(root, { recursive: true, force: true }),
  };
}
export function run(args: string[]): ReturnType<typeof Bun.spawnSync> {
  return Bun.spawnSync(["bun", path.join(import.meta.dir, "compare-toc-evidence.ts"), ...args], {
    cwd: process.cwd(),
  });
}
