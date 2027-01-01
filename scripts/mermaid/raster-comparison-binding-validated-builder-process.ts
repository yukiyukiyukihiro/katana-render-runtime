import { isDeepStrictEqual } from "node:util";
import { builderNanoseconds, proofBuilderInput } from "./raster-comparison-binding-physical-file";
import { object, text } from "./raster-comparison-binding-role-config-input";
import type { JsonObject } from "./raster-json-input";
import type { RasterFileIdentity, RasterRole } from "./raster-production-binding";
export function validatedBuilderProcess(
  proof: JsonObject,
  role: RasterRole,
  root: string,
  pins: Map<string, RasterFileIdentity>,
) {
  const owner = object(
    JSON.parse(proofBuilderInput(proof.ownerObservation, pins).bytes.toString("utf8")),
    "raster owner",
  );
  const lifecycle = object(
    JSON.parse(proofBuilderInput(proof.lifecycle, pins).bytes.toString("utf8")),
    "raster lifecycle",
  );
  const process = object(proof.browserProcess, "raster browser process");
  const identity = object(lifecycle.identity, "raster owned child");
  if (
    owner.actualExit !== 0 ||
    owner.reaped !== true ||
    owner.cwd !== root ||
    owner.label !== `mermaid-raster-${role}` ||
    !isDeepStrictEqual(owner.errors, []) ||
    lifecycle.exitCode !== 0 ||
    lifecycle.groupClosed !== true ||
    lifecycle.rawFdsClosed !== true ||
    lifecycle.failure !== null ||
    lifecycle.cleanupFailure !== null ||
    owner.pid !== identity.pid ||
    identity.processGroupId !== owner.pid ||
    identity.sessionId !== owner.pid ||
    process.producerPid !== owner.pid ||
    process.producerExitCode !== owner.actualExit ||
    process.reaped !== owner.reaped ||
    process.groupGone !== lifecycle.groupClosed
  )
    throw new Error("Raster producer exit/reap/group proof differs");
  const start = text(process.producerStartIdentity).match(/^(\d+)\.(\d{6})$/);
  if (start === null) throw new Error("Invalid raster producer start identity");
  const startUs = BigInt(start[1] as string) * 1_000_000n + BigInt(start[2] as string);
  if (
    startUs < builderNanoseconds(owner.startedNs) / 1000n ||
    startUs > builderNanoseconds(owner.endedNs) / 1000n
  )
    throw new Error("Raster producer identity is outside the owned spawn interval");
  validateBuilderBrowserObservations(proof, process, pins);
  const config = object(
    JSON.parse(proofBuilderInput(proof.config, pins).bytes.toString("utf8")),
    "raster session input",
  );
  if (config.role !== role || config.attempt !== proof.attempt || config.nonce !== proof.nonce)
    throw new Error("Raster process session input differs");
  return process;
}
function validateBuilderBrowserObservations(
  proof: JsonObject,
  process: JsonObject,
  pins: Map<string, RasterFileIdentity>,
) {
  if (!Array.isArray(proof.browserObservations) || proof.browserObservations.length !== 2)
    throw new Error("Raster process proof requires both live browser observations");
  const paths = new Set<string>();
  for (const pin of proof.browserObservations) {
    const input = proofBuilderInput(pin, pins);
    if (paths.has(input.identity.path)) throw new Error("Raster browser observation was reused");
    paths.add(input.identity.path);
    const value = object(JSON.parse(input.bytes.toString("utf8")), "live browser observation");
    const measured = object(value.osMeasurement, "browser OS measurement");
    const producer = object(measured.producer, "live producer");
    const browser = object(measured.browser, "live browser");
    if (
      value.schema !== "katana-own-browser-identity-observation-v1" ||
      value.role !== proof.role ||
      value.attempt !== proof.attempt ||
      value.nonce !== proof.nonce ||
      value.collectorExitCode !== 0 ||
      value.collectorReaped !== true ||
      measured.beforeEndEqual !== true ||
      producer.pid !== process.producerPid ||
      producer.startIdentity !== process.producerStartIdentity ||
      browser.pid !== process.pid ||
      browser.startIdentity !== process.startIdentity ||
      !isDeepStrictEqual(browser.argv, process.argv)
    )
      throw new Error("Live raster browser/producer observations differ");
  }
}
