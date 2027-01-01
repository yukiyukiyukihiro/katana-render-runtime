import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { type JsonValue, sha256 } from "./mermaid-pair-manifest";
import type { FileRecord } from "./native-build-receipt";
export function createCapacityProtectionFixture(refCount = 34) {
  const root = fs.realpathSync(
    fs.mkdtempSync(path.join(os.tmpdir(), "katana-capacity-protection-")),
  );
  const physical = (filePath: string) => {
    const stats = fs.statSync(filePath, { bigint: true });
    return {
      ...recordFile(filePath),
      device: Number(stats.dev),
      inode: Number(stats.ino),
      mode: Number(stats.mode & 0o7777n),
      mtimeNs: stats.mtimeNs.toString(),
      ctimeNs: stats.ctimeNs.toString(),
    };
  };
  const refs = Array.from({ length: refCount }, (_, index) => {
    const filePath = path.join(root, `protected-${index}`);
    fs.writeFileSync(filePath, `ordinary pure fixture ${index}`);
    return physical(filePath);
  });
  const registryPath = path.join(root, "registry.json");
  fs.writeFileSync(
    registryPath,
    JSON.stringify({
      schema: "krr-protected-refs-successor-v1",
      physicalRefCount: refCount,
      refs: refs.map((item) => ({
        path: item.path,
        sha256: item.sha256,
        size: item.size,
        dev: item.device,
        ino: item.inode,
        mode: item.mode,
      })),
    }),
  );
  const registry = physical(registryPath);
  const environmentValue = JSON.stringify(refs.map((item) => item.path));
  const environment = {
    PATH: "/ordinary/no-command",
    HOME: root,
    RUSTFLAGS: "-D warnings",
    CARGO_CAPACITY_PROTECTED_REFS: environmentValue,
  };
  const pins: { [key: string]: JsonValue } = {
    capacityProtection: { registry, refCount, refs },
  };
  const proof: { [key: string]: JsonValue } = {
    schema: "krr-native-capacity-protection-v1",
    refCount,
    registryBefore: registry,
    registryAfter: structuredClone(registry),
    refsBefore: refs,
    refsAfter: structuredClone(refs),
    environmentValue,
    environmentSha256: sha256(Buffer.from(environmentValue, "utf8")),
    parentEnvironmentValue: null,
    attemptToken: "protection-unit-attempt",
    beforeNs: "99",
    afterNs: "151",
    capacityPolicy: {
      metric: "unique-inode-allocated-bytes",
      metric_version: 1,
      baseline_bytes: 8053063680,
      threshold_bytes: 16106127360,
      factor: 2,
      target: path.join(root, "target"),
    },
  };
  const build: { [key: string]: JsonValue } = {
    cwd: root,
    attemptToken: "protection-unit-attempt",
    startedNs: "100",
    endedNs: "150",
    environment: { ...environment },
  };
  const artifact: { [key: string]: JsonValue } = {
    ownedCargo: { environment: { ...environment } },
    pinsBefore: structuredClone(pins),
    pinsAfter: structuredClone(pins),
  };
  const request: { [key: string]: JsonValue } = {
    pins: structuredClone(pins),
    environment: { ...environment },
    buildEnvironment: { ...environment },
  };
  return { root, refs, registryPath, proof, build, artifact, request, environmentValue, physical };
}
export function requireFirst<T>(values: readonly T[], description: string): T {
  const first = values[0];
  if (first === undefined) {
    throw new Error(`Expected at least one entry in ${description}`);
  }
  return first;
}
export function capacityObject(value: JsonValue | undefined): { [key: string]: JsonValue } {
  if (value === null || value === undefined || Array.isArray(value) || typeof value !== "object") {
    throw new Error("Expected capacity test object");
  }
  return value;
}
export function rewriteCapacityRegistry(
  fixture: ReturnType<typeof createCapacityProtectionFixture>,
  mutate: (registry: { [key: string]: JsonValue }) => void,
) {
  const registry = capacityObject(
    JSON.parse(fs.readFileSync(fixture.registryPath, "utf8")) as JsonValue,
  );
  mutate(registry);
  fs.writeFileSync(fixture.registryPath, JSON.stringify(registry));
  fixture.proof.registryBefore = fixture.physical(fixture.registryPath);
  fixture.proof.registryAfter = structuredClone(fixture.proof.registryBefore);
  for (const pins of [
    fixture.request.pins,
    fixture.artifact.pinsBefore,
    fixture.artifact.pinsAfter,
  ]) {
    capacityObject(pins).capacityProtection = {
      registry: capacityObject(fixture.proof.registryBefore),
      refCount: fixture.refs.length,
      refs: fixture.proof.refsBefore as JsonValue[],
    };
  }
}
export function recordFile(filePath: string): FileRecord {
  const contents = fs.readFileSync(filePath);
  return { path: filePath, sha256: sha256(contents), size: contents.length };
}
