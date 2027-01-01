import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import {
  type FileProvenance,
  type OfficialRendererProvenanceInput,
  primaryStageForReferenceMode,
  Stage,
} from "./official-renderer-provenance-input";
import { validateInput } from "./official-renderer-provenance-stage-integrity";

export {
  type OfficialRendererPrimaryStage,
  type OfficialRendererProvenanceInput,
  primaryStageForDiagramType,
  primaryStageForReferenceMode,
  primarySvgForStages,
} from "./official-renderer-provenance-input";
export { validateOfficialRendererStageIntegrity } from "./official-renderer-provenance-stage-integrity";
export function writeOfficialRendererProvenance(input: OfficialRendererProvenanceInput): string {
  validateInput(input);
  const runtimeScripts = input.runtimeScripts.map(fileProvenance);
  const configSourceFiles = input.configSourceFiles.map(fileProvenance);
  const rendererAssets = {
    mermaid: fileProvenance(input.mermaidJs),
    zenuml: fileProvenance(input.mermaidZenumlJs),
    runtimeScripts,
    configSourceFiles,
  };

  const outputDir = path.resolve(input.outputDir);
  fs.mkdirSync(outputDir, { recursive: true });
  const provenanceRoot = path.join(outputDir, ".provenance");
  fs.mkdirSync(provenanceRoot, { recursive: true });
  const slugDigest = sha256(Buffer.from(input.fixture.slug, "utf8")).slice(0, 16);
  const attemptDir = fs.mkdtempSync(path.join(provenanceRoot, `${slugDigest}-`));

  const stageFiles = {
    rawMermaid: writeStage(attemptDir, Stage.raw, input.stages.rawSvg),
    restored: writeStage(attemptDir, Stage.restored, input.stages.restoredSvg),
    normalized: writeStage(attemptDir, Stage.normalized, input.stages.normalizedSvg),
  };
  const primaryStage = primaryStageForReferenceMode(input.referenceMode, input.stages.diagramType);
  const manifest = {
    schema: "katana-mermaid-render-provenance-v1",
    diagnosticOnly: true,
    accepted: false,
    referenceMode: input.referenceMode,
    referenceScope: input.referenceScope,
    fixture: {
      slug: input.fixture.slug,
      title: input.fixture.title,
      originalSource: input.stages.originalSource,
      originalSourceSha256: sha256(Buffer.from(input.stages.originalSource, "utf8")),
      canonicalSource: input.fixture.canonicalSource ?? input.stages.originalSource,
      canonicalSourceSha256: sha256(
        Buffer.from(input.fixture.canonicalSource ?? input.stages.originalSource, "utf8"),
      ),
      fenceLanguage: input.fixture.fenceLanguage ?? null,
      capturedFenceSource: input.fixture.originalFenceSource ?? input.stages.originalSource,
      capturedFenceSourceSha256: sha256(
        Buffer.from(input.fixture.originalFenceSource ?? input.stages.originalSource, "utf8"),
      ),
      sourceAdapterPolicy:
        input.fixture.fenceLanguage === "zenuml" ? "zenuml-prefix-v1" : "mermaid-fence-lines-v1",
      markdownSha256:
        input.fixture.markdown === undefined
          ? null
          : sha256(Buffer.from(input.fixture.markdown, "utf8")),
    },
    sources: {
      preprocessed: input.stages.preprocessedSource,
      preprocessedSha256: sha256(Buffer.from(input.stages.preprocessedSource, "utf8")),
      renderInput: input.stages.renderSource,
      renderInputSha256: sha256(Buffer.from(input.stages.renderSource, "utf8")),
      i18nReplacements: input.stages.replacements,
    },
    diagramType: input.stages.diagramType,
    primaryStage,
    primarySvgSha256: stageFiles[primaryStage].sha256,
    primarySvgBytes: stageFiles[primaryStage].bytes,
    mermaidVersion: input.stages.mermaidVersion,
    theme: { name: input.themeName, variables: input.themeVariables },
    config: {
      mermaid: input.mermaidConfig,
      normalizationRequest: input.normalizationRequest,
    },
    rendererAssets,
    stages: stageFiles,
  };
  const manifestPath = path.join(attemptDir, "manifest.json");
  fs.writeFileSync(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`, { flag: "wx" });
  return manifestPath;
}
function fileProvenance(filePath: string): FileProvenance {
  const absolutePath = path.resolve(filePath);
  const bytes = fs.readFileSync(absolutePath);
  const versionMatch = absolutePath.match(/(?:^|[\\/])(\d+\.\d+\.\d+)(?=[\\/])/);
  return {
    path: absolutePath,
    sha256: sha256(bytes),
    bytes: bytes.byteLength,
    declaredVersion: versionMatch?.[1] ?? null,
  };
}
function writeStage(directory: string, fileName: string, svg: string) {
  const bytes = Buffer.from(svg, "utf8");
  fs.writeFileSync(path.join(directory, fileName), bytes, { flag: "wx" });
  return { path: fileName, sha256: sha256(bytes), bytes: bytes.byteLength };
}
function sha256(bytes: Buffer): string {
  return createHash("sha256").update(bytes).digest("hex");
}
