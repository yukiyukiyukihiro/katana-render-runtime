import { expect, test } from "bun:test";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { z } from "zod";
import {
  NATIVE_WIDTH_CONSUMER_PINS,
  PUBLISHED_WIDTH_CONSUMER_PINS,
} from "../runtime-bundles/native-width-consumer-contract";
import { registryConsumerRoot } from "../runtime-bundles/published-inputs";
import { publishedMermaidInputs } from "../runtime-bundles/published-mermaid";
import { NATIVE_WIDTH_TEST_CONSUMERS } from "./owned-input-paths";
import { inspectNativeWidthTraceRoute } from "./owned-validation-contract";
import { verifyNativeWidthConsumers } from "./owned-width-profile";
import { write, writeJson } from "./validation-fixture-writer";
import { track } from "./validation-git-track";
import {
  nativeWidthBBoxTracePath,
  nativeWidthProfilePath,
  nativeWidthTraceDirectory,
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

  test("Rust test trace reads the tracked Mermaid entrypoint and rejects module drift", () => {
    const root = nativeWidthTraceFixture();
    const name = `${nativeWidthTraceDirectory}/js_runtime.rs` as const;
    const { source, sha256 } = publishedMermaidInputs()(name);
    const reviewed = '#[path = "js_runtime_native_width_tests.rs"]';
    expect(source).toContain(reviewed);
    write(root, name, source);
    track(root);
    // fixtureは追跡したファイルを読む。照合する入口と他の入力は同じ公開版に揃える。
    const tracked = new Set<string>(NATIVE_WIDTH_TEST_CONSUMERS);
    const context = { root: registryConsumerRoot, tracked };
    const others = NATIVE_WIDTH_TEST_CONSUMERS.filter((key) => key !== name);
    const otherInputs = others.map((key) => ({
      path: key,
      sha256: PUBLISHED_WIDTH_CONSUMER_PINS[key] ?? null,
    }));
    const legacyInputs = others.map((key) => ({
      path: key,
      sha256: NATIVE_WIDTH_CONSUMER_PINS[key],
    }));
    expect(
      verifyNativeWidthConsumers({ root, tracked }, [...legacyInputs, { path: name, sha256 }]),
    ).toBe(false);
    expect(
      verifyNativeWidthConsumers(context, [
        ...otherInputs,
        { path: name, sha256: NATIVE_WIDTH_CONSUMER_PINS[name] },
      ]),
    ).toBe(false);
    const accepts = (report: ReturnType<typeof inspectNativeWidthTraceRoute>, digest: string) => {
      const entry = report.nativeWidthTrace.consumerSources.filter((row) => row.path === name);
      expect(entry).toEqual([{ path: name, sha256: digest }]);
      return verifyNativeWidthConsumers(context, [...otherInputs, ...entry]);
    };
    expect(accepts(inspectNativeWidthTraceRoute(root), sha256)).toBe(true);
    const changed = source.replace(reviewed, '#[path = "other_tests.rs"]');
    write(root, name, changed);
    const report = inspectNativeWidthTraceRoute(root);
    expect(accepts(report, createHash("sha256").update(changed).digest("hex"))).toBe(false);
    expect(report.issues).toContainEqual(
      expect.objectContaining({
        code: "native-test-trace-consumer-unverified",
        path: nativeWidthTracePath,
      }),
    );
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
