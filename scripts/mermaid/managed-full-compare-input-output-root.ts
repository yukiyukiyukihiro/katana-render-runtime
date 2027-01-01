import fs from "node:fs";
import path from "node:path";
import { z } from "zod";
import type { RasterFileIdentity } from "./raster-production-binding";

const absolutePath = z
  .string()
  .refine((value) => path.isAbsolute(value) && path.resolve(value) === value);
const sha256 = z.string().regex(/^[a-f0-9]{64}$/);
const filePin = z.object({ path: absolutePath, sha256 }).strict();
const languageInput = z
  .object({
    fixtures: absolutePath,
    officialTemplate: filePin,
    officialReceipt: filePin,
    officialProcessEvidence: filePin,
    officialPairDirectory: absolutePath,
    nativeFrameEvidence: filePin.optional(),
    nativeFrameCapture: z
      .object({
        probeBinary: filePin,
        config: filePin,
        fontContext: filePin,
        buildProof: z
          .object({
            bundleManifest: filePin.refine((value) => path.basename(value.path) === "bundle.json"),
            artifactPath: z
              .string()
              .min(1)
              .refine(
                (value) =>
                  !path.isAbsolute(value) &&
                  value.split(/[\\/]/).every((part) => part !== ".." && part !== ""),
              ),
            artifactSha256: sha256,
          })
          .strict(),
      })
      .strict()
      .optional(),
  })
  .strict();
export const managedFullCompareRequestSchema = z
  .object({
    schema: z.literal("krr-mermaid-managed-full-run-request-v1"),
    repositoryRoot: absolutePath,
    outputRoot: absolutePath,
    sourceManifest: filePin,
    protectedRegistry: filePin,
    binary: absolutePath,
    runtime: filePin,
    tools: z
      .object({
        cargo: filePin,
        rustc: filePin,
        python: filePin,
        bun: filePin,
        mermaidJs: filePin,
        mermaidZenUmlJs: filePin,
      })
      .strict(),
    languages: z.object({ en: languageInput, ja: languageInput }).strict(),
  })
  .strict();
export type ManagedFullCompareRequest = z.infer<typeof managedFullCompareRequestSchema>;
export type LanguageName = keyof ManagedFullCompareRequest["languages"];
export interface PinnedInputs {
  files: Map<string, RasterFileIdentity>;
  directories: Map<string, DirectoryIdentity>;
  fixtureSources: Record<LanguageName, FixtureSourcePin[]>;
}
export interface FixtureSourcePin {
  slug: string;
  path: string;
  markdownSha256: string;
  originalFenceSourceSha256: string;
  canonicalSourceSha256: string;
  empty: boolean;
}
export interface LanguageFixtureInventory {
  slugs: string[];
  sources: FixtureSourcePin[];
}
export interface DirectoryIdentity {
  path: string;
  dev: string;
  ino: string;
  mode: number;
  mtimeNs: string;
  ctimeNs: string;
}
export function parseManagedFullCompareRequest(value: unknown): ManagedFullCompareRequest {
  return managedFullCompareRequestSchema.parse(value);
}
export function assertManagedOutputRoot(outputRoot: string, repositoryRoot: string): void {
  const tmpRoot = path.join(repositoryRoot, "tmp");
  assertCanonicalDirectory(tmpRoot, "ignored tmp output root");
  const ignoreRules = fs.readFileSync(path.join(repositoryRoot, ".gitignore"), "utf8");
  if (
    !ignoreRules.split(/\r?\n/).includes("tmp") ||
    fs.existsSync(path.join(tmpRoot, ".gitignore"))
  ) {
    throw new Error("Repository tmp output must remain ignored by the root .gitignore");
  }
  const relativeToTmp = path.relative(tmpRoot, outputRoot);
  const parent = path.dirname(outputRoot);
  if (fs.realpathSync(parent) !== parent || fs.existsSync(outputRoot)) {
    throw new Error("Full comparison output root must be new under a canonical parent");
  }
  if (
    relativeToTmp === "" ||
    relativeToTmp === ".." ||
    relativeToTmp.startsWith(`..${path.sep}`) ||
    path.isAbsolute(relativeToTmp)
  ) {
    throw new Error(
      "Full comparison output root must be inside the ignored repository tmp directory",
    );
  }
}
export function assertCanonicalDirectory(directory: string, label: string): void {
  const stat = fs.lstatSync(directory);
  if (stat.isSymbolicLink() || !stat.isDirectory() || fs.realpathSync(directory) !== directory) {
    throw new Error(`${label} must be a canonical directory: ${directory}`);
  }
}
