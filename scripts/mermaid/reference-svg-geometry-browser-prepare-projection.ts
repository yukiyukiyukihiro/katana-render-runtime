import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { type Browser, chromium } from "playwright";
import { expect } from "playwright/test";
import { fileSha256 } from "./mermaid-pair-manifest";
import {
  rasterizeNeutralSvgBatch,
  rasterizePaintProjectedReferenceBatch,
} from "./neutral-svg-browser-rasterizer";
import { MagickOps } from "./reference_image_ops";
import type { ProjectionRun } from "./reference-svg-geometry-browser-font-isolation-input";
import { requirePaintProjectionObservation } from "./reference-svg-geometry-browser-native-shape-bridge-fixture";
import { runAaColorControl } from "./reference-svg-geometry-browser-natural-view-box-sizing";
import { createPaintProjectionFixture } from "./reference-svg-geometry-browser-render-paint-projection-fixture";
export async function edgeSupport(browser: Browser) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "krr-chrome-aa-color-control-"));
  const page = await browser.newPage({
    viewport: { width: 160, height: 80 },
    deviceScaleFactor: 1,
  });
  try {
    await runAaColorControl(root, page);
  } finally {
    await page.close();
    fs.rmSync(root, { recursive: true, force: true });
  }
}
export async function prepareProjection(run: ProjectionRun, browser: Browser) {
  const fixtureRoot = fs.realpathSync(
    fs.mkdtempSync(path.join(os.tmpdir(), "krr-paint-projection-")),
  );
  run.root = fixtureRoot;
  run.fixturePage = await browser.newPage({
    viewport: { width: 1520, height: 845 },
    deviceScaleFactor: 1,
  });
  const fixture = await createPaintProjectionFixture(fixtureRoot, run.fixturePage),
    [projectedResult, neutralResult] = await Promise.allSettled([
      rasterizePaintProjectedReferenceBatch(
        [fixture.input],
        path.join(fixtureRoot, "projected"),
        "dark",
      ),
      rasterizeNeutralSvgBatch(
        [fixture.neutralOfficial, fixture.neutralCandidate],
        path.join(fixtureRoot, "neutral"),
        "dark",
      ),
    ] as const);
  if (projectedResult.status === "rejected" && neutralResult.status === "rejected") {
    throw new AggregateError(
      [projectedResult.reason, neutralResult.reason],
      "Paint projection raster batches failed",
    );
  }
  if (projectedResult.status === "rejected") throw projectedResult.reason;
  if (neutralResult.status === "rejected") throw neutralResult.reason;
  const projected = projectedResult.value,
    neutral = neutralResult.value,
    magick = new MagickOps(path.join(fixtureRoot, "magick"), null, "dark"),
    projectedRecord = projected.records[0],
    neutralOfficial = neutral.records.find((record) => record.role === "official"),
    neutralCandidate = neutral.records.find((record) => record.role === "candidate");
  if (
    projectedRecord === undefined ||
    neutralOfficial === undefined ||
    neutralCandidate === undefined
  ) {
    throw new Error("Paint projection fixture did not produce every expected raster");
  }
  run.observation = {
    fixture,
    projectedBrowser: {
      path: projected.browserExecutablePath,
      sha256: projected.browserExecutableSha256,
    },
    neutralBrowser: {
      path: neutral.browserExecutablePath,
      sha256: neutral.browserExecutableSha256,
    },
    projectedReferencePngPath: projectedRecord.projectedReferencePngPath,
    neutralOfficialPngPath: neutralOfficial.neutralPngPath,
    neutralCandidatePngPath: neutralCandidate.neutralPngPath,
    magick,
    projectedDirectory: path.join(fixtureRoot, "projected"),
    neutralDirectory: path.join(fixtureRoot, "neutral"),
  };
}
export async function browserIdentity(run: ProjectionRun) {
  const { projectedBrowser, neutralBrowser } = requirePaintProjectionObservation(run.observation);
  const identityServer = await chromium.launchServer({ headless: true });
  try {
    const spawnedExecutable = identityServer.process().spawnfile;
    if (spawnedExecutable === undefined || !path.isAbsolute(spawnedExecutable)) {
      throw new Error("Launched Chromium process executable path is unavailable");
    }
    const actualExecutable = fs.realpathSync(spawnedExecutable);
    const actualSha256 = fileSha256(actualExecutable);
    expect(projectedBrowser.path).toBe(actualExecutable);
    expect(neutralBrowser.path).toBe(actualExecutable);
    expect(projectedBrowser.sha256).toBe(actualSha256);
    expect(neutralBrowser.sha256).toBe(actualSha256);
  } finally {
    await identityServer.close();
  }
}
export async function closeProjection(run: ProjectionRun) {
  try {
    await run.pendingScore;
    await Promise.allSettled(run.pendingProjection === undefined ? [] : [run.pendingProjection]);
    if (run.observation !== undefined) {
      expect(run.observation.fixture.input.candidateSvgSha256).toBe(
        fileSha256(run.observation.fixture.input.candidateSvgPath),
      );
    }
  } finally {
    try {
      await run.fixturePage?.close();
    } finally {
      if (run.root !== undefined) fs.rmSync(run.root, { recursive: true, force: true });
    }
  }
}
