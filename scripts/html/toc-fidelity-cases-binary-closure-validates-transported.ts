import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { validateCatalogBinaryClosure } from "./catalog-capture-binary";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
import {
  matchTocEntries,
  tocBinaryFromBuildReport,
  tocBinaryPathFromBuildReport,
} from "./toc-fidelity";
import { entry } from "./toc-fidelity-fixture-entry";
export function registerBinaryClosureValidatesTransported(): void {
  test("binary closure validates transported files without resolving logical paths on this host", () => {
    const directory = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "krr-closure-")));
    const logical = {
      manifest: "C:\\proof\\manifest.json",
      proof: "C:\\proof\\proof.json",
      report: "C:\\proof\\build.jsonl",
      binary: "C:\\proof\\binary",
      source: "C:\\target\\runtime",
    };
    const payload = Object.fromEntries(
      ["manifest", "proof", "report", "binary"].map((name) => [name, path.join(directory, name)]),
    );
    const file = (name: string): string => {
      const value = payload[name];
      if (!value) throw new Error("missing fixture");
      return value;
    };
    fs.writeFileSync(file("binary"), "binary");
    const sha = sha256File(file("binary"));
    fs.writeFileSync(
      file("report"),
      JSON.stringify({
        reason: "compiler-artifact",
        executable: logical.source,
        target: { name: "katana_render_runtime", kind: ["lib"] },
        profile: { test: true },
      }),
    );
    const reportSha = sha256File(file("report"));
    fs.writeFileSync(
      file("proof"),
      JSON.stringify({
        schema: "krr-html84-capture-binary-v1",
        buildReport: logical.report,
        buildReportSha256: reportSha,
        source: logical.source,
        path: logical.binary,
        sha256: sha,
      }),
    );
    fs.writeFileSync(
      file("manifest"),
      JSON.stringify({
        schema: "krr-html84-catalog-captures-v2",
        binaryPath: logical.binary,
        binarySha256: sha,
        binaryProof: { path: logical.proof, sha256: sha256File(file("proof")) },
        currentBuild: {
          path: logical.report,
          sha256: reportSha,
          source: logical.source,
          binarySha256: sha,
        },
      }),
    );
    const files = (["manifest", "proof", "report", "binary"] as const).map((name) => ({
      path: logical[name],
      sha256: sha256File(file(name)),
      payloadPath: file(name),
    }));
    const request = path.join(directory, "request");
    const write = (entries: typeof files) =>
      fs.writeFileSync(
        request,
        JSON.stringify({
          schema: "krr-html84-binary-closure-request-v1",
          manifest: { path: logical.manifest, sha256: files[0]?.sha256 },
          files: entries,
        }),
      );
    try {
      write(files);
      expect(validateCatalogBinaryClosure(request).requestSha256).toBe(sha256File(request));
      write([
        ...files.slice(0, 3),
        { path: "C:\\proof\\other", sha256: sha, payloadPath: file("binary") },
      ]);
      expect(() => validateCatalogBinaryClosure(request)).toThrow();
      write([...files.slice(0, 3), files[0] as (typeof files)[number]]);
      expect(() => validateCatalogBinaryClosure(request)).toThrow();
      write(files);
      fs.writeFileSync(file("binary"), "changed");
      expect(() => validateCatalogBinaryClosure(request)).toThrow();
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
  test("rejects missing reordered or substituted TOC coverage", () => {
    const second = { ...entry, destination: "child", hash: "#child" };
    expect(() => matchTocEntries([entry, second], [entry, second])).not.toThrow();
    expect(() => matchTocEntries([entry, second], [entry])).toThrow("coverage differs");
    expect(() => matchTocEntries([entry, second], [second, entry])).toThrow("coverage differs");
    expect(() => matchTocEntries([entry], [second])).toThrow("coverage differs");
  });
  test("selects exactly one runtime library test executable from Cargo output", () => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), "krr-toc-build-"));
    const report = path.join(directory, "build.jsonl");
    const executable = path.join(directory, "runtime-test");
    const otherExecutable = path.join(directory, "other-runtime-test");
    fs.writeFileSync(executable, "current artifact");
    fs.writeFileSync(otherExecutable, "second artifact");
    const artifact = {
      reason: "compiler-artifact",
      executable,
      target: { name: "katana_render_runtime", kind: ["lib"] },
      profile: { test: true },
    };
    const write = (items: JsonValue[]) =>
      fs.writeFileSync(report, items.map((item) => JSON.stringify(item)).join("\n"));
    try {
      write([
        { ...artifact, executable: path.join(directory, "removed-runtime-test") },
        { ...artifact, target: { name: "dependency", kind: ["lib"] } },
        artifact,
      ]);
      expect(tocBinaryFromBuildReport(report)).toBe(executable);
      expect(() => tocBinaryPathFromBuildReport(report)).toThrow();
      write([artifact]);
      expect(tocBinaryPathFromBuildReport(report)).toBe(executable);
      write([{ ...artifact, profile: { test: false } }]);
      expect(() => tocBinaryFromBuildReport(report)).toThrow();
      write([artifact, { ...artifact, executable: otherExecutable }]);
      expect(() => tocBinaryFromBuildReport(report)).toThrow();
    } finally {
      fs.unlinkSync(report);
      fs.unlinkSync(executable);
      fs.unlinkSync(otherExecutable);
      fs.rmdirSync(directory);
    }
  });
}
