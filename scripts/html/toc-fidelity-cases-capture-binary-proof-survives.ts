import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { assertCatalogBinaryProof, freezeCatalogBinary } from "./catalog-capture-binary";
import { sha256File } from "./reference-capture";
import { tocBinaryFromBuildReport, validateTocEntries } from "./toc-fidelity";
import { entry } from "./toc-fidelity-fixture-entry";
export function registerCaptureBinaryProofSurvives(): void {
  test("requires every visible TOC destination with its navigation hash", () => {
    expect(validateTocEntries([entry])).toEqual([entry]);
    expect(() => validateTocEntries([entry, entry])).toThrow("Duplicate");
    expect(() => validateTocEntries([{ ...entry, targetVisible: false }])).toThrow("invisible");
    expect(() => validateTocEntries([{ ...entry, hash: "#other" }])).toThrow("Invalid");
    expect(() => validateTocEntries([{ ...entry, scrollY: Number.NaN }])).toThrow("Invalid");
  });
  test("capture binary proof survives source removal and rejects altered bindings", () => {
    const directory = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "krr-capture-proof-")));
    const source = path.join(directory, "source");
    const binary = path.join(directory, "frozen");
    const report = path.join(directory, "build.jsonl");
    const proofPath = path.join(directory, "proof.json");
    fs.writeFileSync(source, "binary");
    fs.writeFileSync(binary, "binary");
    fs.writeFileSync(
      report,
      JSON.stringify({
        reason: "compiler-artifact",
        executable: source,
        target: { name: "katana_render_runtime", kind: ["lib"] },
        profile: { test: true },
      }),
    );
    const sha = sha256File(binary);
    const proof = {
      schema: "krr-html84-capture-binary-v1",
      buildReport: report,
      buildReportSha256: sha256File(report),
      source,
      path: binary,
      sha256: sha,
    };
    fs.writeFileSync(proofPath, JSON.stringify(proof));
    const ref = { path: proofPath, sha256: sha256File(proofPath) };
    try {
      fs.unlinkSync(source);
      expect(() => tocBinaryFromBuildReport(report)).toThrow();
      expect(() => assertCatalogBinaryProof(ref, binary, sha)).not.toThrow();
      expect(() => assertCatalogBinaryProof(ref, `${binary}-other`, sha)).toThrow();
      fs.writeFileSync(proofPath, JSON.stringify({ ...proof, source: `${source}-other` }));
      expect(() =>
        assertCatalogBinaryProof({ ...ref, sha256: sha256File(proofPath) }, binary, sha),
      ).toThrow();
      fs.writeFileSync(proofPath, JSON.stringify({ ...proof, path: `${binary}-other` }));
      expect(() =>
        assertCatalogBinaryProof({ ...ref, sha256: sha256File(proofPath) }, binary, sha),
      ).toThrow();
      fs.writeFileSync(proofPath, JSON.stringify(proof));
      fs.writeFileSync(binary, "changed");
      expect(() => assertCatalogBinaryProof(ref, binary, sha)).toThrow();
      fs.writeFileSync(binary, "binary");
      fs.appendFileSync(report, " ");
      expect(() => assertCatalogBinaryProof(ref, binary, sha)).toThrow();
      fs.appendFileSync(proofPath, " ");
      expect(() => assertCatalogBinaryProof(ref, binary, sha)).toThrow();
    } finally {
      fs.unlinkSync(binary);
      fs.unlinkSync(report);
      fs.unlinkSync(proofPath);
      fs.rmdirSync(directory);
    }
  });
  test("catalog freeze binds the selected build executable and refuses a reused destination", () => {
    const directory = fs.realpathSync(
      fs.mkdtempSync(path.join(os.tmpdir(), "krr-capture-freeze-")),
    );
    const source = path.join(directory, "source");
    const report = path.join(directory, "build.jsonl");
    const output = path.join(directory, "capture");
    fs.writeFileSync(source, "binary");
    fs.writeFileSync(
      report,
      JSON.stringify({
        reason: "compiler-artifact",
        executable: source,
        target: { name: "katana_render_runtime", kind: ["lib"] },
        profile: { test: true },
      }),
    );
    try {
      const ref = freezeCatalogBinary(report, output);
      const binary = path.join(`${output}-binary`, "runtime-tests");
      expect(() => assertCatalogBinaryProof(ref, binary, sha256File(source))).not.toThrow();
      expect(() => freezeCatalogBinary(report, output)).toThrow();
    } finally {
      fs.unlinkSync(path.join(`${output}-binary`, "proof.json"));
      fs.unlinkSync(path.join(`${output}-binary`, "runtime-tests"));
      fs.rmdirSync(`${output}-binary`);
      fs.unlinkSync(source);
      fs.unlinkSync(report);
      fs.rmdirSync(directory);
    }
  });
}
