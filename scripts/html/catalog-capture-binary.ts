import fs from "node:fs";
import path from "node:path";
import {
  assertCatalogManifestBinaryProof,
  currentCatalogBuild,
} from "./catalog-capture-binary-closure";
import type {
  CatalogBinaryProofRef,
  CatalogCurrentBuild,
} from "./catalog-capture-binary-current-build";
import { sha256File } from "./reference-capture";
import { tocBinaryFromBuildReport, tocBinaryPathFromBuildReport } from "./toc-fidelity";

export {
  assertCatalogBinaryProof,
  assertCatalogManifestBinaryProof,
  currentCatalogBuild,
  validateCatalogBinaryClosure,
} from "./catalog-capture-binary-closure";
export {
  CATALOG_CAPTURE_SCHEMA,
  type CatalogBinaryProofRef,
  type CatalogCurrentBuild,
} from "./catalog-capture-binary-current-build";
export function resumeCatalogBinary(
  buildReport: string,
  observationPath: string,
  finalizedPath: string,
): {
  binary: string;
  proof: CatalogBinaryProofRef;
  currentBuild: CatalogCurrentBuild;
} {
  const observation = JSON.parse(
    fs.readFileSync(fs.realpathSync(observationPath), "utf8"),
  ) as Record<string, unknown>;
  const finalized = JSON.parse(fs.readFileSync(fs.realpathSync(finalizedPath), "utf8")) as Record<
    string,
    unknown
  >;
  assertCatalogManifestBinaryProof(observation);
  assertCatalogManifestBinaryProof(finalized);
  const observationProof = observation.binaryProof as CatalogBinaryProofRef;
  const finalizedProof = finalized.binaryProof as CatalogBinaryProofRef;
  if (
    observation.binaryPath !== finalized.binaryPath ||
    observation.binarySha256 !== finalized.binarySha256 ||
    observationProof.path !== finalizedProof.path ||
    observationProof.sha256 !== finalizedProof.sha256
  )
    throw new Error("catalog resume binary identity differs");
  const currentBuild = currentCatalogBuild(buildReport);
  if (currentBuild.binarySha256 !== finalized.binarySha256)
    throw new Error("catalog resume current build differs");
  return { binary: finalized.binaryPath as string, proof: finalizedProof, currentBuild };
}
export function freezeCatalogBinary(buildReport: string, output: string): CatalogBinaryProofRef {
  const report = fs.realpathSync(buildReport);
  const reportSha256 = sha256File(report);
  const source = tocBinaryFromBuildReport(report);
  if (tocBinaryPathFromBuildReport(report) !== source)
    throw new Error("catalog build selection differs");
  if (fs.realpathSync(source) !== source)
    throw new Error("catalog build executable is not canonical");
  const sourceSha256 = sha256File(source);
  const frozen = path.resolve(`${output}-binary`, "runtime-tests");
  const result = Bun.spawnSync([
    "python3",
    path.join(import.meta.dir, "../release/freeze_html_capture_binary.py"),
    "--source",
    source,
    "--destination",
    frozen,
  ]);
  if (result.exitCode !== 0)
    throw new Error(`binary freeze failed: ${new TextDecoder().decode(result.stderr)}`);
  const value = JSON.parse(new TextDecoder().decode(result.stdout)) as Record<string, unknown>;
  if (
    value.source !== source ||
    value.path !== frozen ||
    value.sha256 !== sourceSha256 ||
    fs.realpathSync(frozen) !== frozen ||
    sha256File(frozen) !== sourceSha256 ||
    sha256File(source) !== sourceSha256 ||
    sha256File(report) !== reportSha256
  )
    throw new Error("catalog binary freeze identity differs");
  const proof = {
    schema: "krr-html84-capture-binary-v1",
    buildReport: report,
    buildReportSha256: reportSha256,
    source,
    path: frozen,
    sha256: sourceSha256,
  };
  const proofPath = path.join(path.dirname(frozen), "proof.json");
  fs.writeFileSync(proofPath, `${JSON.stringify(proof)}\n`, { flag: "wx" });
  return { path: proofPath, sha256: sha256File(proofPath) };
}
