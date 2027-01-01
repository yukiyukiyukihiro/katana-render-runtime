import fs from "node:fs";
import path from "node:path";
import {
  type BinaryFileResolver,
  CATALOG_CAPTURE_SCHEMA,
  type CatalogBinaryProofRef,
  type CatalogCurrentBuild,
  closureFiles,
  closureRecord,
  liveBinaryFile,
} from "./catalog-capture-binary-current-build";
import { sha256File } from "./reference-capture";
import { tocBinaryFromBuildReport, tocBinaryPathFromBuildReport } from "./toc-fidelity";
export function validateCatalogBinaryClosure(requestPath: string): Record<string, unknown> {
  if (!path.isAbsolute(requestPath) || fs.realpathSync(requestPath) !== requestPath)
    throw new Error("catalog closure request must be canonical");
  const requestSha256 = sha256File(requestPath);
  const request = closureRecord(JSON.parse(fs.readFileSync(requestPath, "utf8")));
  if (
    Object.keys(request).sort().join(",") !== "files,manifest,schema" ||
    request.schema !== "krr-html84-binary-closure-request-v1"
  )
    throw new Error("catalog closure request differs");
  const manifest = closureRecord(request.manifest);
  if (
    Object.keys(manifest).sort().join(",") !== "path,sha256" ||
    typeof manifest.path !== "string" ||
    typeof manifest.sha256 !== "string"
  )
    throw new Error("catalog closure manifest pin differs");
  const files = closureFiles(request.files);
  const used = new Set<string>();
  const resolve: BinaryFileResolver = (logical, sha) => {
    const file = files.get(logical);
    if (!file || file.sha256 !== sha) throw new Error("catalog closure file missing or differs");
    used.add(logical);
    return liveBinaryFile(file.payloadPath, sha);
  };
  const captured = closureRecord(
    JSON.parse(fs.readFileSync(resolve(manifest.path, manifest.sha256), "utf8")),
  );
  assertCatalogManifestBinaryProof(captured, resolve);
  if (used.size !== files.size || sha256File(requestPath) !== requestSha256)
    throw new Error("catalog closure contains unused files or changed request");
  return { schema: "krr-html84-binary-closure-result-v1", requestSha256, manifest };
}
export function assertCatalogManifestBinaryProof(
  manifest: Record<string, unknown>,
  resolve: BinaryFileResolver = liveBinaryFile,
): void {
  const ref = manifest.binaryProof;
  if (
    manifest.schema !== CATALOG_CAPTURE_SCHEMA ||
    typeof manifest.binaryPath !== "string" ||
    typeof manifest.binarySha256 !== "string" ||
    !/^[a-f0-9]{64}$/u.test(manifest.binarySha256) ||
    typeof ref !== "object" ||
    ref === null ||
    Array.isArray(ref)
  )
    throw new Error("catalog capture v2 binary proof is required");
  const value = ref as Record<string, unknown>;
  if (
    Object.keys(value).sort().join(",") !== "path,sha256" ||
    typeof value.path !== "string" ||
    typeof value.sha256 !== "string" ||
    !/^[a-f0-9]{64}$/u.test(value.sha256)
  )
    throw new Error("catalog capture binary proof reference differs");
  assertCatalogBinaryProof(
    { path: value.path, sha256: value.sha256 },
    manifest.binaryPath,
    manifest.binarySha256,
    resolve,
  );
  assertCatalogCurrentBuild(manifest.currentBuild, manifest.binarySha256, resolve);
}
function assertCatalogCurrentBuild(
  value: unknown,
  binarySha256: string,
  resolve: BinaryFileResolver,
): void {
  if (typeof value !== "object" || value === null || Array.isArray(value))
    throw new Error("catalog current build is invalid");
  const build = value as Record<string, unknown>;
  if (
    Object.keys(build).sort().join(",") !== "binarySha256,path,sha256,source" ||
    typeof build.path !== "string" ||
    typeof build.sha256 !== "string" ||
    typeof build.source !== "string" ||
    build.binarySha256 !== binarySha256 ||
    tocBinaryPathFromBuildReport(resolve(build.path, build.sha256)) !== build.source
  )
    throw new Error("catalog current build binding differs");
}
export function currentCatalogBuild(buildReport: string): CatalogCurrentBuild {
  const report = fs.realpathSync(buildReport);
  const reportSha = sha256File(report);
  const source = tocBinaryFromBuildReport(report);
  if (fs.realpathSync(source) !== source || tocBinaryPathFromBuildReport(report) !== source)
    throw new Error("catalog current build selection differs");
  const binarySha256 = sha256File(source);
  if (sha256File(report) !== reportSha) throw new Error("catalog current build report changed");
  return { path: report, sha256: reportSha, source, binarySha256 };
}
export function assertCatalogBinaryProof(
  ref: CatalogBinaryProofRef,
  binary: string,
  sha: string,
  resolve: BinaryFileResolver = liveBinaryFile,
): void {
  const proof = JSON.parse(fs.readFileSync(resolve(ref.path, ref.sha256), "utf8")) as Record<
    string,
    unknown
  >;
  if (
    Object.keys(proof).sort().join(",") !==
      "buildReport,buildReportSha256,path,schema,sha256,source" ||
    proof.schema !== "krr-html84-capture-binary-v1" ||
    typeof proof.buildReport !== "string" ||
    typeof proof.buildReportSha256 !== "string" ||
    typeof proof.source !== "string" ||
    proof.path !== binary ||
    proof.sha256 !== sha ||
    tocBinaryPathFromBuildReport(resolve(proof.buildReport, proof.buildReportSha256)) !==
      proof.source
  )
    throw new Error("catalog binary build binding differs");
  resolve(binary, sha);
}
