import { afterAll, expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import {
  browserMismatchProjection,
  parseOwnedBrowserMeasurement,
  sameBrowserExecutable,
  uniqueOwnBrowserPid,
} from "./raster-browser-observation";
import { closeCaptureObservation } from "./raster-capture-observation";
import { physicalFileIdentity } from "./raster-comparison-binding";
import {
  captureSample,
  loadedSample,
  mutateProcessSample,
  rawSvg,
} from "./raster-producer-observation-fixture-mutate-process-sample";
import { processSample, root } from "./raster-producer-observation-fixture-session";
import { rasterSha256 } from "./raster-production-binding";
import { assertScreenshotPublishedBytes } from "./raster-production-session";
export function registerBrowserMismatchProjectionExposes(): void {
  afterAll(() => {
    fs.rmSync(root, { recursive: true, force: true });
  });
  test("browser executable matching accepts the same inode and rejects a byte-identical copy", () => {
    const directory = fs.mkdtempSync(path.join(root, "browser-executable-"));
    const argvPath = path.join(directory, "argv-browser"),
      osPath = path.join(directory, "os-browser"),
      copyPath = path.join(directory, "copy-browser");
    fs.writeFileSync(argvPath, "same bytes");
    fs.linkSync(argvPath, osPath);
    fs.copyFileSync(argvPath, copyPath);
    const identity = physicalFileIdentity(argvPath);
    const linked = fs.statSync(osPath, { bigint: true });
    expect([linked.dev.toString(), linked.ino.toString()]).toEqual([
      String(identity.dev),
      String(identity.ino),
    ]);
    const copy = physicalFileIdentity(copyPath);
    expect(copy.ino).not.toBe(identity.ino);
    expect(copy.sha256).toBe(identity.sha256);
    expect(sameBrowserExecutable(identity, osPath)).toBe(true);
    expect(sameBrowserExecutable(identity, copyPath)).toBe(false);
  });
  test("browser mismatch projection exposes only fixed comparisons", () => {
    const directory = fs.mkdtempSync(path.join(root, "browser-identity-"));
    const first = path.join(directory, "first"),
      second = path.join(directory, "second");
    fs.writeFileSync(first, "same bytes");
    fs.writeFileSync(second, "same bytes");
    const projection = browserMismatchProjection(physicalFileIdentity(first), second, 3);
    expect(projection).toEqual({
      schema: "katana-browser-mismatch-projection-v1",
      pidAndAncestryVerified: true,
      observationBeforeEndEqual: true,
      argc: 3,
      osIdentityAvailable: true,
      realpathEqual: false,
      deviceInodeEqual: false,
      sha256Equal: true,
    });
    expect(JSON.stringify(projection)).not.toContain(directory);
    expect(
      browserMismatchProjection(physicalFileIdentity(first), path.join(directory, "missing"), 3),
    ).toMatchObject({
      osIdentityAvailable: false,
      realpathEqual: null,
      deviceInodeEqual: null,
      sha256Equal: null,
    });
  });
  test("own-browser CDP selects only the unique browser PID", () => {
    expect(
      uniqueOwnBrowserPid({
        processInfo: [
          { type: "renderer", id: 201 },
          { type: "browser", id: 103 },
        ],
      }),
    ).toBe(103);
    for (const input of [
      {},
      { processInfo: [] },
      {
        processInfo: [
          { type: "browser", id: 103 },
          { type: "browser", id: 104 },
        ],
      },
      { processInfo: [{ type: "browser", id: 1.5 }] },
    ])
      expect(() => uniqueOwnBrowserPid(input)).toThrow();
  });
  test("owned OS identity parser retains PID/start/argv and linked producer ancestry", () => {
    const parsed = parseOwnedBrowserMeasurement(processSample(), 103, 101);
    expect(parsed.parentChain).toEqual([
      { pid: 102, startIdentity: "unit-driver" },
      { pid: 101, startIdentity: "unit-producer" },
    ]);
    expect(parsed.argv).toEqual(["/unit/browser", "--unit"]);
  });
  test("OS identity rejects PID mismatch, missing closure and foreign parent chain", () => {
    for (const field of ["pid", "closure", "parent", "start", "collector"] as const) {
      const input = processSample();
      mutateProcessSample(input, field);
      expect(() => parseOwnedBrowserMeasurement(input, 103, 101)).toThrow();
    }
  });
  test("screenshot returned Buffer must equal both temporary and published bytes", () => {
    const original = Buffer.from("unit-image"),
      changed = Buffer.from("white-replacement");
    expect(() => assertScreenshotPublishedBytes(original, original, original)).not.toThrow();
    expect(() => assertScreenshotPublishedBytes(original, changed, original)).toThrow();
    expect(() => assertScreenshotPublishedBytes(original, original, changed)).toThrow();
  });
  test("capture closure derives hashes from independently expected and actually observed DOM", () => {
    const before = captureSample(),
      actual = closeCaptureObservation(rawSvg, loadedSample(), before, structuredClone(before));
    expect(actual.domSha256Before).toBe(actual.domSha256After);
    expect(actual.resized).toBe(false);
    expect(actual.svg.inputSha256).toBe(rasterSha256(rawSvg));
    expect(actual.svg.expectedDomSha256).toBe(actual.svg.beforeDomSha256);
    expect(() =>
      closeCaptureObservation(
        Buffer.from("different expected raw"),
        loadedSample(),
        before,
        before,
      ),
    ).toThrow("input/DOM binding");
  });
  test(
    "capture closure rejects DOM/bounds/viewport/scale/theme/readiness drift",
    assertCaptureDrift,
  );
}

function assertCaptureDrift() {
  for (const field of ["dom", "bounds", "viewport", "scale", "theme", "fonts", "images"] as const) {
    const before = captureSample(),
      after = structuredClone(before);
    if (field === "dom") after.domHtml = "changed";
    if (field === "bounds") after.bounds.width++;
    if (field === "viewport") after.viewport.width++;
    if (field === "scale") after.deviceScaleFactor = 2;
    if (field === "theme") after.theme = "light";
    if (field === "fonts") after.fontsReady = false;
    if (field === "images") after.imagesDecoded = false;
    expect(() => closeCaptureObservation(rawSvg, loadedSample(), before, after)).toThrow();
  }
}
