import { expect, test } from "bun:test";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { z } from "zod";
import { PUBLISHED_WIDTH_CONSUMER_PINS } from "../runtime-bundles/native-width-consumer-contract";
import { inspectNativeWidthTraceRoute } from "./owned-validation-contract";
import { fixtures } from "./validation-fixture-state";
import { write, writeJson } from "./validation-fixture-writer";
import { track } from "./validation-git-track";
import { fixture } from "./validation-template-copy";

export const nativeWidthTraceDirectory =
  "crates/katana-render-runtime/src/markdown/mermaid_renderer";

export const nativeWidthTracePath = `${nativeWidthTraceDirectory}/js_runtime_native_width_trace.js`;

export const nativeWidthBBoxTracePath = `${nativeWidthTraceDirectory}/js_runtime_native_width_bbox_trace.js`;

export const nativeWidthHostPath = `${nativeWidthTraceDirectory}/js_runtime_native_width_trace_host.d.ts`;

export const nativeWidthProfilePath = "scripts/quality/tsconfig-owned-native-width-trace.json";

export function nativeWidthTraceFixture(): string {
  const root = fixture();
  const actual = path.resolve(import.meta.dir, "../..");
  for (const name of [
    nativeWidthTracePath,
    nativeWidthBBoxTracePath,
    nativeWidthHostPath,
    nativeWidthProfilePath,
    "scripts/quality/tsconfig-owned-native-pure-utilities.json",
  ])
    write(root, name, fs.readFileSync(path.join(actual, name), "utf8"));
  const pkg = z
    .looseObject({ scripts: z.record(z.string(), z.string()) })
    .parse(JSON.parse(fs.readFileSync(path.join(root, "package.json"), "utf8")));
  pkg.scripts.typecheck += ` && tsc --noEmit -p ${nativeWidthProfilePath}`;
  writeJson(root, "package.json", pkg);
  writeJson(root, "biome.json", { files: { includes: ["scripts/**", "crates/**", "tests/**"] } });
  track(root);
  return root;
}
export function validationTraceProfile(): void {
  test("native width isolated compiler rejects wrong bridge, node and DOM contracts", () => {
    const root = fs.mkdtempSync(path.join(os.tmpdir(), "native-width-types-"));
    fixtures.push(root);
    const actual = path.resolve(import.meta.dir, "../..");
    const negative = path.join(root, "negative.js");
    write(
      root,
      "negative.js",
      [
        '__katanaMeasureText = () => "wrong";',
        "__katanaMeasureSvgTextMetrics = () => ({ advance: 1, ascent: 2 });",
        "document.body;",
        'setProbeFont(1, "bold");',
      ].join("\n"),
    );
    writeJson(root, "tsconfig.json", {
      extends: path.join(actual, nativeWidthProfilePath),
      files: [
        path.join(actual, nativeWidthTracePath),
        path.join(actual, nativeWidthBBoxTracePath),
        path.join(actual, nativeWidthHostPath),
        negative,
      ],
    });
    let diagnostics = "";
    try {
      execFileSync(
        "bunx",
        ["--no-install", "tsc", "--noEmit", "-p", path.join(root, "tsconfig.json")],
        {
          cwd: actual,
          encoding: "utf8",
          stdio: ["ignore", "pipe", "pipe"],
        },
      );
    } catch (error) {
      const failed = z.object({ status: z.number(), stdout: z.string() }).parse(error);
      expect(failed.status).toBeGreaterThan(0);
      diagnostics = failed.stdout;
    }
    for (const line of [1, 2, 3, 4]) expect(diagnostics).toContain(`negative.js(${line},`);
    expect(diagnostics).toContain("NativeWidthSvgMetrics");
    expect(diagnostics).toContain("NativeWidthTraceDocument");
    expect(diagnostics).toContain("NativeWidthTraceNode");
  });

  test("KRR native width trace verifies published Mermaid inputs and isolated types", () => {
    const report = inspectNativeWidthTraceRoute(path.resolve(import.meta.dir, "../.."));
    expect(report.nativeWidthTrace).toMatchObject({
      present: true,
      consumerVerified: true,
      typeProfileVerified: true,
    });
    const consumerPaths = [
      `${nativeWidthTraceDirectory}/js_runtime.rs`,
      `${nativeWidthTraceDirectory}/js_runtime_native_width_tests.rs`,
      `${nativeWidthTraceDirectory}/js_runtime_native_width_c4_description_tests.rs`,
      `${nativeWidthTraceDirectory}/js_runtime_native_width_c4_tests.rs`,
      `${nativeWidthTraceDirectory}/js_runtime_native_width_ishikawa_tests.rs`,
      `${nativeWidthTraceDirectory}/js_runtime_native_width_helpers.rs`,
      nativeWidthBBoxTracePath,
      `${nativeWidthTraceDirectory}/js_runtime_native_width_oracle_boundary_tests.rs`,
    ] as const;
    expect(report.nativeWidthTrace.consumerSources).toEqual(
      consumerPaths.map((path) => ({
        path,
        sha256: z.string().length(64).parse(PUBLISHED_WIDTH_CONSUMER_PINS[path]),
      })),
    );
    expect(report.javascriptTypeCoverage.mandatoryPaths).toContain(nativeWidthTracePath);
    expect(report.javascriptTypeCoverage.mandatoryPaths).toContain(nativeWidthBBoxTracePath);
    expect(report.javascriptTypeCoverage.deferredProductPaths).not.toContain(nativeWidthTracePath);
    expect(report.issues.filter((issue) => issue.code.startsWith("native-test-trace-"))).toEqual(
      [],
    );
  });
}
