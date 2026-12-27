import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { z } from "zod";
import {
  NATIVE_WIDTH_CONSUMER_PINS,
  PUBLISHED_WIDTH_CONSUMER_PINS,
} from "../runtime-bundles/native-width-consumer-contract";
import { registryConsumerRoot } from "../runtime-bundles/published-inputs";
import { NATIVE_WIDTH_TEST_CONSUMERS } from "./owned-input-paths";
import { inspectNativeWidthTraceRoute } from "./owned-validation-contract";
import { verifyNativeWidthConsumers } from "./owned-width-profile";
import { writeJson } from "./validation-fixture-writer";
import {
  nativeWidthBBoxTracePath,
  nativeWidthProfilePath,
  nativeWidthTraceFixture,
  nativeWidthTracePath,
} from "./validation-trace-profile";

export function validationTraceBindings(): void {
  test("KRR checks every published Mermaid digest and requires tracked local inputs", () => {
    const context = { root: registryConsumerRoot, tracked: new Set([nativeWidthBBoxTracePath]) };
    const published = NATIVE_WIDTH_TEST_CONSUMERS.map((name) => ({
      path: name,
      sha256: PUBLISHED_WIDTH_CONSUMER_PINS[name] ?? null,
    }));
    expect(verifyNativeWidthConsumers(context, published)).toBe(true);
    for (const source of published) {
      const missing = published.filter((row) => row !== source);
      expect(verifyNativeWidthConsumers(context, missing)).toBe(false);
      const changed = [...missing, { ...source, sha256: "0".repeat(64) }];
      expect(verifyNativeWidthConsumers(context, changed)).toBe(false);
    }
    expect(verifyNativeWidthConsumers({ ...context, tracked: new Set() }, published)).toBe(false);
    const local = { root: import.meta.dir, tracked: new Set<string>(NATIVE_WIDTH_TEST_CONSUMERS) };
    const legacy = NATIVE_WIDTH_TEST_CONSUMERS.map((name) => ({
      path: name,
      sha256: NATIVE_WIDTH_CONSUMER_PINS[name],
    }));
    expect(verifyNativeWidthConsumers(local, legacy)).toBe(true);
    expect(verifyNativeWidthConsumers(context, legacy)).toBe(false);
    expect(verifyNativeWidthConsumers(local, published)).toBe(false);
  });

  test.each([nativeWidthTracePath, nativeWidthBBoxTracePath])(
    "Rust test trace rejects missing reviewed input: %s",
    (name) => {
      const root = nativeWidthTraceFixture();
      fs.unlinkSync(path.join(root, name));
      const report = inspectNativeWidthTraceRoute(root);
      if (name !== nativeWidthTracePath)
        expect(report.nativeWidthTrace.consumerVerified).toBe(false);
      expect(report.issues).toContainEqual(
        expect.objectContaining({
          code: "unsafe-or-missing-source",
          path: name,
        }),
      );
      expect(report.javascriptTypeCoverage.deferredProductPaths).not.toContain(
        nativeWidthTracePath,
      );
    },
  );

  test("actual Rust test trace cannot fall back to another JS profile", () => {
    const root = nativeWidthTraceFixture();
    const pkg = z
      .looseObject({ scripts: z.record(z.string(), z.string()) })
      .parse(JSON.parse(fs.readFileSync(path.join(root, "package.json"), "utf8")));
    pkg.scripts.typecheck =
      pkg.scripts.typecheck?.replace(` && tsc --noEmit -p ${nativeWidthProfilePath}`, "") ?? "";
    writeJson(root, "package.json", pkg);
    const report = inspectNativeWidthTraceRoute(root);
    expect(report.javascriptTypeCoverage.mandatoryPaths).toContain(nativeWidthTracePath);
    expect(report.nativeWidthTrace.typeProfileVerified).toBe(false);
    expect(report.issues).toContainEqual(
      expect.objectContaining({
        code: "native-test-trace-type-profile-unverified",
        path: nativeWidthTracePath,
      }),
    );
  });

  test.each([
    ["lib", ["ES2024", "DOM"]],
    ["types", ["node"]],
    ["checkJs", false],
    ["noUncheckedIndexedAccess", false],
    ["exactOptionalPropertyTypes", false],
  ] as const)("Rust test trace cannot weaken isolated %s", (name, value) => {
    const root = nativeWidthTraceFixture();
    const config = z
      .looseObject({ compilerOptions: z.record(z.string(), z.unknown()).optional() })
      .parse(JSON.parse(fs.readFileSync(path.join(root, nativeWidthProfilePath), "utf8")));
    config.compilerOptions = { [name]: value };
    writeJson(root, nativeWidthProfilePath, config);
    const report = inspectNativeWidthTraceRoute(root);
    expect(report.nativeWidthTrace.typeProfileVerified).toBe(false);
    expect(report.issues).toContainEqual(
      expect.objectContaining({
        code: "native-test-trace-type-profile-unverified",
        path: nativeWidthTracePath,
      }),
    );
  });
}
