import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import type { MermaidPairManifest } from "./mermaid-pair-manifest";
import type { BrowserHandle } from "./official-renderer-types";
import {
  collectorPath,
  type ObservedBrowserIdentity,
  observeActualBrowserIdentity,
  requireApprovedBrowserObservationRoute,
} from "./raster-browser-observation";
import { physicalFileIdentity } from "./raster-comparison-binding";
import type { JsonInput } from "./raster-json-input";
import {
  type RasterBindingRow,
  type RasterCaptureState,
  type RasterEndpoint,
  type RasterFileIdentity,
  type RasterRole,
  rasterSha256,
} from "./raster-production-binding";
import {
  browserIdentityCore,
  parseRasterSessionConfig,
  pin,
  pinAssets,
  validateBrowserObservation,
} from "./raster-production-session-config";
import { finish, recordPublishedPair } from "./raster-production-session-finish";
import type { RasterProductionSessionOptions } from "./raster-production-session-options";
export class RasterProductionSession {
  static fromPinnedConfig(configPath: string, expectedSha256: string) {
    const identity = physicalFileIdentity(configPath),
      bytes = fs.readFileSync(configPath);
    if (
      !/^[a-f0-9]{64}$/.test(expectedSha256) ||
      rasterSha256(bytes) !== expectedSha256 ||
      identity.sha256 !== expectedSha256
    ) {
      throw new Error("Externally pinned raster producer config SHA differs");
    }
    const value = JSON.parse(bytes.toString("utf8")) as JsonInput;
    const options = parseRasterSessionConfig(value);
    const output = fs.realpathSync(options.outputDir),
      config = fs.realpathSync(configPath);
    const relative = path.relative(output, config);
    if (
      relative === "" ||
      (relative !== ".." && !relative.startsWith(`..${path.sep}`) && !path.isAbsolute(relative))
    ) {
      throw new Error("Raster producer config must be outside producer output");
    }
    const session = new RasterProductionSession(options);
    session.pinInput(configPath, bytes);
    return session;
  }

  private readonly files = new Map<string, RasterFileIdentity>();
  private readonly endpoints: RasterEndpoint[];
  private readonly rows: RasterBindingRow[] = [];
  private browserBefore: ObservedBrowserIdentity | null = null;
  private browserEnd: ObservedBrowserIdentity | null = null;
  private closed = false;

  constructor(readonly options: RasterProductionSessionOptions) {
    for (const directory of [options.attempt, options.outputDir]) {
      if (!path.isAbsolute(directory) || path.resolve(directory) !== directory)
        throw new Error("Absolute fresh raster attempt/output required");
    }
    if (
      !options.nonce ||
      options.inventory.length === 0 ||
      new Set(options.inventory).size !== options.inventory.length ||
      !isDeepStrictEqual(options.inventory, [...options.inventory].sort())
    )
      throw new Error("Fresh nonce and ordered exact inventory required");
    if (
      new Set(options.endpoints.map((row) => row.name)).size !== options.endpoints.length ||
      ["producer", "playwright", "lock", "runtime", "font", "config"].some(
        (kind) => !options.endpoints.some((row) => row.kind === kind),
      )
    ) {
      throw new Error("Raster session physical tool endpoints are incomplete or duplicated");
    }
    this.endpoints = options.endpoints.map((spec) => {
      const identity = pin(this.files, spec.path);
      return {
        name: spec.name,
        kind: spec.kind,
        version: spec.version,
        before: identity,
        end: identity,
      };
    });
  }

  requireReady(role: RasterRole, outputDir: string, inventory: string[]) {
    if (
      this.options.role !== role ||
      this.options.outputDir !== outputDir ||
      !isDeepStrictEqual(inventory, this.options.inventory)
    ) {
      throw new Error("Raster session role/output/exact inventory differs");
    }
    requireApprovedBrowserObservationRoute(this.options.observerPython);
    pin(this.files, this.options.observerPython);
    pin(this.files, collectorPath());
  }

  async observeBrowserBefore(browser: BrowserHandle) {
    if (this.browserBefore !== null) throw new Error("Raster browser observation reused");
    this.browserBefore = await observeActualBrowserIdentity(browser, this.options);
    validateBrowserObservation(this.files, this.browserBefore);
  }

  async observeBrowserEnd(browser: BrowserHandle) {
    const observation = await observeActualBrowserIdentity(browser, this.options);
    validateBrowserObservation(this.files, observation);
    if (
      this.browserBefore === null ||
      !isDeepStrictEqual(browserIdentityCore(this.browserBefore), browserIdentityCore(observation))
    ) {
      throw new Error("Actual raster browser identity changed");
    }
    this.browserEnd = observation;
  }

  markBrowserClosed() {
    this.closed = true;
  }

  pinInput(filePath: string, consumed: Buffer) {
    if (rasterSha256(consumed) !== pin(this.files, filePath).sha256)
      throw new Error("Consumed raster input differs from observed physical source");
  }
  pinAssets(assets: Array<{ path: string; sha256: string }>) {
    return pinAssets(this.files, assets);
  }

  recordPublishedPair(input: {
    manifest: MermaidPairManifest;
    sourceSvg: Buffer;
    renderedSvg: Buffer;
    screenshot: Buffer;
    attemptPng: Buffer;
    publishedPng: Buffer;
    capture: RasterCaptureState;
    rawSvgSha256: string;
    canonicalSourceSha256: string;
  }) {
    return recordPublishedPair(
      this.browserBefore,
      this.browserEnd,
      this.closed,
      this.options,
      this.rows,
      this.files,
      input,
    );
  }

  finish() {
    return finish(
      this.closed,
      this.browserBefore,
      this.browserEnd,
      this.rows,
      this.options,
      this.files,
      this.endpoints,
    );
  }
}
