import fs from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { chromium } from "playwright";
import { captureMarkerFixture } from "./svg-marker-browser-capture-fixture";
import {
  fixturePath,
  hash,
  INVENTORY,
  parseMarkerInventory,
  ROOT,
  VIEWPORT_HEIGHT,
  WIDTH,
} from "./svg-marker-browser-capture-inventory";

export { captureMarkerFixture } from "./svg-marker-browser-capture-fixture";
export { fixturePath, parseMarkerInventory } from "./svg-marker-browser-capture-inventory";
export async function captureMarkerInventory(output: string): Promise<void> {
  const tmp = fs.realpathSync(path.resolve("tmp"));
  if (
    !path.isAbsolute(output) ||
    path.dirname(output) !== fs.realpathSync(path.dirname(output)) ||
    !output.startsWith(`${tmp}${path.sep}`)
  )
    throw new Error("output must be a canonical path under tmp");
  const inventoryBytes = fs.readFileSync(INVENTORY);
  const value: unknown = JSON.parse(inventoryBytes.toString("utf8"));
  const entries = parseMarkerInventory(value);
  fs.mkdirSync(output);
  const server = await chromium.launchServer({ channel: "chrome", headless: true });
  try {
    const spawned = server.process().spawnfile;
    if (!path.isAbsolute(spawned)) throw new Error("launched Chrome executable is not absolute");
    const executable = fs.realpathSync(spawned);
    const tool = { executable, sha256: hash(fs.readFileSync(executable)) };
    const browser = await chromium.connect(server.wsEndpoint());
    try {
      const page = await browser.newPage({
        viewport: { width: WIDTH, height: VIEWPORT_HEIGHT },
        deviceScaleFactor: 1,
      });
      try {
        const captures = [];
        for (const [index, entry] of entries.cases.entries()) {
          const upstream = fixturePath(ROOT, entry.input.replace(/\.svg$/, ".png"));
          if (hash(fs.readFileSync(upstream)) !== entry.upstreamPngSha256)
            throw new Error("upstream PNG SHA differs");
          const result = await captureMarkerFixture(page, ROOT, entry);
          const pngPath = `${String(index).padStart(2, "0")}.png`;
          fs.writeFileSync(path.join(output, pngPath), result.png, { flag: "wx" });
          captures.push({
            ...entry,
            png: { path: pngPath, sha256: hash(result.png) },
            resources: result.resources,
            font: result.font,
          });
        }
        if (hash(fs.readFileSync(executable)) !== tool.sha256)
          throw new Error("Chrome executable changed during capture");
        fs.writeFileSync(
          path.join(output, "manifest.json"),
          JSON.stringify(
            {
              schema: "krr-svg-marker-browser-capture-v1",
              diagnosticOnly: true,
              requestedWidth: WIDTH,
              inventorySha256: hash(inventoryBytes),
              browserVersion: browser.version(),
              tool,
              captures,
            },
            null,
            2,
          ),
          { flag: "wx" },
        );
      } finally {
        await page.close();
      }
    } finally {
      await browser.close();
    }
  } finally {
    await server.close();
  }
}
if (import.meta.main) {
  const args = parseArgs({
    args: process.argv.slice(2),
    options: { output: { type: "string" } },
    strict: true,
  });
  if (!args.values.output) throw new Error("--output is required");
  await captureMarkerInventory(args.values.output);
}
