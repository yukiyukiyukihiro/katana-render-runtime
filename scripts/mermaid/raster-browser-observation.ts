import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import type { BrowserHandle } from "./official-renderer-types";
import {
  type BrowserObservationRequest,
  type ObservedBrowserIdentity,
  uniqueOwnBrowserPid,
} from "./raster-browser-observation-observed-identity";
import { parseOwnedBrowserMeasurement } from "./raster-browser-observation-owned-measurement";
import { physicalFileIdentity } from "./raster-comparison-binding";
import type { JsonInput } from "./raster-json-input";
import { type RasterFileIdentity, sameRasterFileIdentity } from "./raster-production-binding";

export {
  type BrowserObservationRequest,
  type ObservedBrowserIdentity,
  uniqueOwnBrowserPid,
} from "./raster-browser-observation-observed-identity";
export { parseOwnedBrowserMeasurement } from "./raster-browser-observation-owned-measurement";
export async function observeActualBrowserIdentity(
  browser: BrowserHandle,
  request: BrowserObservationRequest,
): Promise<ObservedBrowserIdentity> {
  requireApprovedBrowserObservationRoute(request.observerPython);
  if (browser.newBrowserCDPSession === undefined || browser.version === undefined) {
    throw new Error("Actual launched browser has no supported own-browser identity API");
  }
  const session = await browser.newBrowserCDPSession();
  let browserPid: number;
  try {
    browserPid = uniqueOwnBrowserPid(await session.send("SystemInfo.getProcessInfo"));
  } finally {
    await session.detach();
  }
  const result = spawnSync(
    request.observerPython,
    [collectorPath(), String(browserPid), String(process.pid)],
    { encoding: "utf8", timeout: 10000, maxBuffer: 1024 * 1024 },
  );
  if (result.error !== undefined || result.status !== 0 || result.signal !== null) {
    throw new Error("Actual owned browser OS identity collector failed");
  }
  const measured = parseOwnedBrowserMeasurement(
    JSON.parse(result.stdout) as JsonInput,
    browserPid,
    process.pid,
  );
  if (measured.collectorPid !== result.pid)
    throw new Error("Actual collector PID differs from owned spawned child");
  const version = browser.version();
  if (version === "") throw new Error("Actual browser version is missing");
  const identity = physicalFileIdentity(measured.argv[0] as string);
  if (!sameBrowserExecutable(identity, measured.osExecutablePath))
    throw new Error(
      `Actual OS browser executable and argv differ: ${JSON.stringify(browserMismatchProjection(identity, measured.osExecutablePath, measured.argv.length))}`,
    );
  const evidence = {
    schema: "katana-own-browser-identity-observation-v1",
    role: request.role,
    attempt: request.attempt,
    nonce: request.nonce,
    cdpBrowserPid: browserPid,
    osMeasurement: JSON.parse(result.stdout) as JsonInput,
    collectorExitCode: result.status,
    collectorReaped: true,
    collectorPid: result.pid,
    python: physicalFileIdentity(request.observerPython),
    collector: physicalFileIdentity(collectorPath()),
    endpoint: { name: "actual-browser", kind: "browser", version, before: identity, end: identity },
  };
  const observationPath = path.join(
    request.attempt,
    `browser-identity-${Date.now()}-${process.hrtime.bigint()}.json`,
  );
  fs.writeFileSync(observationPath, `${JSON.stringify(evidence, null, 2)}\n`, { flag: "wx" });
  // これはproducerの実測rawであり、trusted期待SHA/configは発行しない。
  return {
    endpoint: { name: "actual-browser", kind: "browser", version, before: identity, end: identity },
    observationPath,
    pid: measured.pid,
    startIdentity: measured.startIdentity,
    producerPid: measured.producerPid,
    producerStartIdentity: measured.producerStartIdentity,
    parentChain: measured.parentChain,
    argv: measured.argv,
  };
}
export function sameBrowserExecutable(argvIdentity: RasterFileIdentity, osExecutablePath: string) {
  const osIdentity = physicalFileIdentity(fs.realpathSync(osExecutablePath));
  // macOSの実行パス表記とargvが異なっても、同じ実ファイルの証跡を照合する。
  return sameRasterFileIdentity(argvIdentity, {
    ...osIdentity,
    path: argvIdentity.path,
    canonical: argvIdentity.canonical,
  });
}
export function browserMismatchProjection(
  argvIdentity: RasterFileIdentity,
  osExecutablePath: string,
  argc: number,
) {
  try {
    const osIdentity = physicalFileIdentity(fs.realpathSync(osExecutablePath));
    return {
      schema: "katana-browser-mismatch-projection-v1",
      pidAndAncestryVerified: true,
      observationBeforeEndEqual: true,
      argc,
      osIdentityAvailable: true,
      realpathEqual: argvIdentity.canonical === osIdentity.canonical,
      deviceInodeEqual: argvIdentity.dev === osIdentity.dev && argvIdentity.ino === osIdentity.ino,
      sha256Equal: argvIdentity.sha256 === osIdentity.sha256,
    };
  } catch {
    return {
      schema: "katana-browser-mismatch-projection-v1",
      pidAndAncestryVerified: true,
      observationBeforeEndEqual: true,
      argc,
      osIdentityAvailable: false,
      realpathEqual: null,
      deviceInodeEqual: null,
      sha256Equal: null,
    };
  }
}

export function requireApprovedBrowserObservationRoute(observerPython: string) {
  if (process.platform !== "darwin")
    throw new Error(
      "Actual browser OS identity adapter is currently macOS-only; other platforms fail closed",
    );
  // 既存launch済み同じBrowserのCDP identity照会だけを使い、navigationやbrowser条件を変更しない。
  physicalFileIdentity(observerPython);
  physicalFileIdentity(collectorPath());
}
export function collectorPath() {
  return path.join(path.dirname(fileURLToPath(import.meta.url)), "browser-process-observe.py");
}
