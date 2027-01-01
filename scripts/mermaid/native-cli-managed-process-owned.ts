import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import { fileSha256, type parseJsonValue } from "./mermaid-pair-manifest";
import {
  canonicalRegularFile,
  digestStringRecord,
  type FileRecord,
  verifyFileRecord,
} from "./native-build-receipt";
import { type ManagedOwned, managedLifecycleSchema } from "./native-cli-managed-build-schema";
import { parseManagedJson } from "./native-cli-managed-json";
import { verifyNativeRawFdClosure } from "./native-cli-managed-raw-fd";
export function requireBound(ok: boolean, label: string): void {
  if (!ok) throw new Error(`Managed native CLI ${label}`);
}
export function same(left: unknown, right: unknown, label: string): void {
  requireBound(isDeepStrictEqual(left, right), `${label} differs`);
}
export function read(pin: FileRecord): ReturnType<typeof parseJsonValue> {
  verifyFileRecord(pin, "managed evidence");
  return parseManagedJson(fs.readFileSync(pin.path, "utf8"), "managed evidence");
}
export function owned(
  record: ManagedOwned,
  lifecyclePin: FileRecord,
  role: "build" | "metadata" | "preflight" | "tool-query",
): void {
  const lifecycle = managedLifecycleSchema.parse(read(lifecyclePin));
  requireBound(
    path.basename(lifecyclePin.path) === "lifecycle.json",
    "lifecycle file role differs",
  );
  same(lifecycle.argv, record.argv, "owner argv");
  requireBound(
    lifecycle.role === role &&
      lifecycle.cwd === record.cwd &&
      lifecycle.identity.pid === record.pid &&
      lifecycle.identity.sessionId === record.pid &&
      lifecycle.identity.processGroupId === record.pid &&
      lifecycle.runLimitSeconds ===
        { build: 1800, metadata: 120, preflight: 120, "tool-query": 30 }[role] &&
      BigInt(record.endedNs) >= BigInt(record.startedNs),
    "owner lifecycle binding differs",
  );
  same(
    record.environmentSha256,
    digestStringRecord(record.environment),
    "owner environment digest",
  );
  for (const [index, pin] of [record.stdout, record.stderr].entries()) {
    verifyFileRecord(pin, "managed raw output");
    const raw = lifecycle.raw[index];
    if (raw === undefined) throw new Error("Managed native CLI lifecycle raw missing");
    requireBound(raw.sha256 === pin.sha256, "raw lifecycle hash differs");
    requireBound(
      raw.path ===
        path.join(path.dirname(lifecyclePin.path), index === 0 ? "stdout.raw" : "stderr.raw"),
      "owner raw file role differs",
    );
    canonicalRegularFile(raw.path, "owner raw output");
    requireBound(
      fileSha256(raw.path) === pin.sha256 && fs.statSync(raw.path).size === pin.size,
      "raw copy differs from original owner FD output",
    );
  }
  verifyNativeRawFdClosure(
    lifecycle.nativeRawFdClosure,
    { ...record, parentPid: lifecycle.identity.parentPid },
    lifecycle.raw,
    lifecyclePin.path,
  );
}
