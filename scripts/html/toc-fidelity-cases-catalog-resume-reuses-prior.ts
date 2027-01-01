import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { freezeCatalogBinary, resumeCatalogBinary } from "./catalog-capture-binary";
import { sha256File } from "./reference-capture";
export function registerCatalogResumeReusesPrior(): void {
  test("catalog resume reuses prior frozen path and rejects a changed current build", () => {
    const directory = fs.realpathSync(
      fs.mkdtempSync(path.join(os.tmpdir(), "krr-capture-resume-")),
    );
    const source = path.join(directory, "source");
    const report = path.join(directory, "build.jsonl");
    const observation = path.join(directory, "observation.json");
    const finalized = path.join(directory, "finalized.json");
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
      const proof = freezeCatalogBinary(report, path.join(directory, "capture"));
      const binary = path.join(directory, "capture-binary", "runtime-tests");
      const sha = sha256File(binary);
      const manifest = {
        schema: "krr-html84-catalog-captures-v2",
        binaryPath: binary,
        binarySha256: sha,
        binaryProof: proof,
        currentBuild: { path: report, sha256: sha256File(report), source, binarySha256: sha },
      };
      fs.writeFileSync(observation, JSON.stringify(manifest));
      fs.writeFileSync(finalized, JSON.stringify(manifest));
      expect(resumeCatalogBinary(report, observation, finalized).binary).toBe(binary);
      expect(resumeCatalogBinary(report, observation, finalized).proof).toEqual(proof);
      const otherProof = path.join(directory, "other-proof.json");
      fs.copyFileSync(proof.path, otherProof);
      fs.writeFileSync(
        finalized,
        JSON.stringify({ ...manifest, binaryProof: { ...proof, path: otherProof } }),
      );
      expect(() => resumeCatalogBinary(report, observation, finalized)).toThrow();
      fs.writeFileSync(finalized, JSON.stringify(manifest));
      fs.writeFileSync(source, "different");
      expect(() => resumeCatalogBinary(report, observation, finalized)).toThrow();
      fs.writeFileSync(source, "binary");
      fs.writeFileSync(finalized, JSON.stringify({ ...manifest, schema: "old" }));
      expect(() => resumeCatalogBinary(report, observation, finalized)).toThrow();
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
}
