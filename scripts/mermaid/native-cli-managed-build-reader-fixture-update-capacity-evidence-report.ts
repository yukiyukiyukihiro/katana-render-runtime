import fs from "node:fs";
import { z } from "zod";
import { type FileRecord, verifyNativeBuildReceipt } from "./native-build-receipt";
import { writeFile } from "./native-classic-capture-test-fixture";
import type { createManagedReaderFixture } from "./native-cli-managed-build-test-fixture";
import { managedControlNames } from "./native-cli-managed-inputs";
export type Fixture = ReturnType<typeof createManagedReaderFixture>;
export const controlManifest = {
  schema: "krr-native-cli-managed-control-inputs-v1",
  control: [...managedControlNames],
};
export function verify(fixture: Fixture) {
  writeFile(fixture.receiptPath, JSON.stringify(fixture.receipt));
  return verifyNativeBuildReceipt(
    fixture.receiptPath,
    fixture.binaryPath,
    fixture.runtimePath,
    fixture.root,
  );
}
export function observation(fixture: Fixture) {
  fixture.receipt.observation = writeFile(
    fixture.receipt.observation.path,
    JSON.stringify(fixture.observation),
  );
}
export function replaceJustResolutionOutput(fixture: Fixture, output: string) {
  const query = fixture.receipt.justResolutionQueries?.[0];
  if (query === undefined) throw new Error("Just resolution fixture missing");
  query.observation.stdout = writeFile(query.observation.stdout.path, output);
  const lifecycle = JSON.parse(fs.readFileSync(query.lifecycle.path, "utf8")) as {
    raw: { path: string; sha256: string }[];
  };
  const raw = lifecycle.raw[0];
  if (raw === undefined) throw new Error("Just lifecycle raw missing");
  raw.sha256 = query.observation.stdout.sha256;
  query.lifecycle = writeFile(query.lifecycle.path, JSON.stringify(lifecycle));
  return query;
}
export function updateCapacityPreflight(
  fixture: Fixture,
  update: (value: { [key: string]: unknown }) => void,
) {
  const pin = fixture.receipt.capacityPreflight;
  const value = JSON.parse(fs.readFileSync(pin.path, "utf8")) as { [key: string]: unknown };
  update(value);
  fixture.receipt.capacityPreflight = writeFile(pin.path, JSON.stringify(value));
}
export function updatePreflightCommand(fixture: Fixture, update: (argv: string[]) => string[]) {
  const pin = fixture.receipt.capacityPreflight;
  const evidence = JSON.parse(fs.readFileSync(pin.path, "utf8")) as { [key: string]: unknown };
  const argv = update(z.array(z.string()).parse(evidence.argv));
  const lifecyclePin = z.object({ path: z.string() }).passthrough().parse(evidence.lifecycle);
  const lifecycle = JSON.parse(fs.readFileSync(lifecyclePin.path, "utf8")) as {
    [key: string]: unknown;
  };
  evidence.argv = argv;
  lifecycle.argv = argv;
  evidence.lifecycle = writeFile(lifecyclePin.path, JSON.stringify(lifecycle));
  fixture.receipt.capacityPreflight = writeFile(pin.path, JSON.stringify(evidence));
}
export function updatePreflightClosure(
  fixture: Fixture,
  update: (closure: Record<string, unknown>, ownerPid: number) => void,
) {
  const pin = fixture.receipt.capacityPreflight;
  const evidence = JSON.parse(fs.readFileSync(pin.path, "utf8")) as Record<string, unknown>;
  const lifecyclePin = z.object({ path: z.string() }).passthrough().parse(evidence.lifecycle);
  const lifecycle = JSON.parse(fs.readFileSync(lifecyclePin.path, "utf8")) as Record<
    string,
    unknown
  >;
  const closure = z.record(z.string(), z.unknown()).parse(lifecycle.nativeRawFdClosure);
  const ownerIdentity = z.record(z.string(), z.unknown()).parse(lifecycle.identity);
  update(closure, z.number().parse(ownerIdentity.pid));
  lifecycle.nativeRawFdClosure = closure;
  evidence.lifecycle = writeFile(lifecyclePin.path, JSON.stringify(lifecycle));
  fixture.receipt.capacityPreflight = writeFile(pin.path, JSON.stringify(evidence));
}
function updateCapacityEvidenceReport(
  evidencePin: FileRecord,
  update: (report: Record<string, unknown>) => void,
) {
  const evidence = JSON.parse(fs.readFileSync(evidencePin.path, "utf8")) as Record<string, unknown>;
  const stdout = z.object({ path: z.string() }).passthrough().parse(evidence.stdout);
  const report = z.record(z.string(), z.unknown()).parse(evidence.report);
  update(report);
  evidence.stdout = writeFile(stdout.path, JSON.stringify(report));
  const lifecyclePin = z.object({ path: z.string() }).passthrough().parse(evidence.lifecycle);
  const lifecycle = JSON.parse(fs.readFileSync(lifecyclePin.path, "utf8")) as Record<
    string,
    unknown
  >;
  const raw = z.array(z.record(z.string(), z.unknown())).parse(lifecycle.raw);
  const firstRaw = raw[0];
  if (firstRaw === undefined) throw new Error("preflight raw stdout missing");
  firstRaw.sha256 = z.object({ sha256: z.string() }).parse(evidence.stdout).sha256;
  lifecycle.raw = raw;
  evidence.lifecycle = writeFile(lifecyclePin.path, JSON.stringify(lifecycle));
  evidence.report = report;
  return writeFile(evidencePin.path, JSON.stringify(evidence));
}
export function updateAcceptedPreflightReport(
  fixture: Fixture,
  update: (report: Record<string, unknown>) => void,
) {
  fixture.receipt.capacityPreflight = updateCapacityEvidenceReport(
    fixture.receipt.capacityPreflight,
    update,
  );
}
export function updateCleanupPreflightReport(
  fixture: Fixture,
  update: (report: Record<string, unknown>) => void,
) {
  const pin = fixture.receipt.capacityPreflight;
  const accepted = JSON.parse(fs.readFileSync(pin.path, "utf8")) as Record<string, unknown>;
  const cleanupPin = z
    .object({ path: z.string(), size: z.number(), sha256: z.string() })
    .parse(accepted.cleanupObservation);
  accepted.cleanupObservation = updateCapacityEvidenceReport(cleanupPin, update);
  fixture.receipt.capacityPreflight = writeFile(pin.path, JSON.stringify(accepted));
}
