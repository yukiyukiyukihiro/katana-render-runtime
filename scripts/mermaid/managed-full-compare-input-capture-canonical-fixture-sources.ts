import fs from "node:fs";
import path from "node:path";
import { FixtureRepository } from "./diagram_update_fixtures";
import { allFilePins } from "./managed-full-compare-input-file-pins";
import {
  assertCanonicalDirectory,
  assertManagedOutputRoot,
  type DirectoryIdentity,
  type LanguageFixtureInventory,
  type LanguageName,
  type ManagedFullCompareRequest,
  type PinnedInputs,
} from "./managed-full-compare-input-output-root";
import { sha256 as digestSha256, fileSha256 } from "./mermaid-pair-manifest";
import { physicalFileIdentity } from "./raster-comparison-binding";
import type { RasterFileIdentity } from "./raster-production-binding";
export function validatePinnedInputs(request: ManagedFullCompareRequest): PinnedInputs {
  assertCanonicalDirectory(request.repositoryRoot, "repository root");
  if (request.binary !== path.join(request.repositoryRoot, "target/debug/krr")) {
    throw new Error("Managed full-run binary must use the canonical workspace target path");
  }
  assertManagedOutputRoot(request.outputRoot, request.repositoryRoot);
  const filePins = allFilePins(request);
  const files = new Map<string, RasterFileIdentity>();
  for (const pin of filePins.values()) files.set(pin.path, assertFilePin(pin));
  for (const language of ["en", "ja"] as const) {
    const probe = request.languages[language].nativeFrameCapture?.probeBinary;
    if (probe !== undefined) assertExecutableProbeBinary(probe.path, language);
  }
  const ignoreFile = path.join(request.repositoryRoot, ".gitignore");
  const ignoreIdentity = assertFilePin({ path: ignoreFile, sha256: fileSha256(ignoreFile) });
  if (files.has(ignoreFile)) throw new Error("Repository ignore file conflicts with an input pin");
  files.set(ignoreFile, ignoreIdentity);
  const fixtureSources = {
    en: captureCanonicalFixtureSources(request.repositoryRoot, "en", files).sources,
    ja: captureCanonicalFixtureSources(request.repositoryRoot, "ja", files).sources,
  };
  const directories = allDirectories(request);
  return { files, directories, fixtureSources };
}
export function captureCanonicalFixtureSources(
  repositoryRoot: string,
  language: LanguageName,
  identities?: Map<string, RasterFileIdentity>,
): LanguageFixtureInventory {
  const directory = path.join(repositoryRoot, "tests/fixtures/mermaid", language);
  assertCanonicalDirectory(directory, `${language} fixtures`);
  const markdownNames = fs
    .readdirSync(directory)
    .filter((name) => name.endsWith(".md"))
    .sort();
  const expectedCount = language === "en" ? 59 : 58;
  if (markdownNames.length !== expectedCount + 1) {
    throw new Error(`${language} canonical fixture directory has an unexpected Markdown inventory`);
  }
  const fixtures = new FixtureRepository(directory).list();
  const nonempty = fixtures.filter((fixture) => (fixture.originalFenceSource ?? "").trim() !== "");
  const empty = fixtures.filter((fixture) => (fixture.originalFenceSource ?? "").trim() === "");
  if (
    fixtures.length !== expectedCount + 1 ||
    nonempty.length !== expectedCount ||
    empty.length !== 1 ||
    new Set(fixtures.map((fixture) => fixture.slug)).size !== fixtures.length
  ) {
    throw new Error(
      `${language} canonical inventory must contain ${expectedCount} nonempty fixtures and one empty fixture`,
    );
  }
  const sources = fixtures.map((fixture) => {
    const stat = fs.lstatSync(fixture.filePath);
    if (
      stat.isSymbolicLink() ||
      !stat.isFile() ||
      fs.realpathSync(fixture.filePath) !== fixture.filePath
    ) {
      throw new Error(`${language} fixture must be a canonical regular file: ${fixture.filePath}`);
    }
    const markdown = fs.readFileSync(fixture.filePath);
    const markdownSha256 = digestSha256(markdown);
    const identity = physicalFileIdentity(fixture.filePath);
    if (identity.sha256 !== markdownSha256) {
      throw new Error(`${language} fixture changed while being pinned: ${fixture.filePath}`);
    }
    identities?.set(fixture.filePath, identity);
    const originalFenceSource = fixture.originalFenceSource ?? "";
    const canonicalSource = fixture.canonicalSource;
    if (canonicalSource === undefined) {
      throw new Error(`${language} fixture has no canonical source: ${fixture.slug}`);
    }
    return {
      slug: fixture.slug,
      path: fixture.filePath,
      markdownSha256,
      originalFenceSourceSha256: digestSha256(Buffer.from(originalFenceSource, "utf8")),
      canonicalSourceSha256: digestSha256(Buffer.from(canonicalSource, "utf8")),
      empty: originalFenceSource.trim() === "",
    };
  });
  return { slugs: nonempty.map((fixture) => fixture.slug).sort(), sources };
}
function allDirectories(request: ManagedFullCompareRequest): Map<string, DirectoryIdentity> {
  const directories = new Map<string, DirectoryIdentity>();
  for (const directory of [
    request.languages.en.fixtures,
    request.languages.en.officialPairDirectory,
    request.languages.ja.fixtures,
    request.languages.ja.officialPairDirectory,
  ]) {
    directories.set(directory, directoryIdentity(directory));
  }
  return directories;
}
function assertFilePin(pin: { path: string; sha256: string }): RasterFileIdentity {
  const stat = fs.lstatSync(pin.path);
  if (stat.isSymbolicLink() || !stat.isFile() || fs.realpathSync(pin.path) !== pin.path) {
    throw new Error(`Pinned input must be a canonical regular file: ${pin.path}`);
  }
  if (fileSha256(pin.path) !== pin.sha256)
    throw new Error(`Pinned input SHA mismatch: ${pin.path}`);
  const identity = physicalFileIdentity(pin.path);
  if (identity.sha256 !== pin.sha256)
    throw new Error(`Pinned input changed while reading: ${pin.path}`);
  return identity;
}
function assertExecutableProbeBinary(filePath: string, language: LanguageName): void {
  try {
    fs.accessSync(filePath, fs.constants.X_OK);
  } catch {
    throw new Error(`${language} native frame probe binary is not executable: ${filePath}`);
  }
}
export function directoryIdentity(directory: string): DirectoryIdentity {
  assertCanonicalDirectory(directory, "input directory");
  const stat = fs.statSync(directory, { bigint: true });
  return {
    path: directory,
    dev: stat.dev.toString(),
    ino: stat.ino.toString(),
    mode: Number(stat.mode),
    mtimeNs: stat.mtimeNs.toString(),
    ctimeNs: stat.ctimeNs.toString(),
  };
}
