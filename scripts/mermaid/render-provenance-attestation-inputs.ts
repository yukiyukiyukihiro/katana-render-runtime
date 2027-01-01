import fs from "node:fs";
import path from "node:path";
import { fileSha256, sha256 } from "./mermaid-pair-manifest";
import type { CliAttestationExpected } from "./native-render-provenance";
import { recordFile } from "./native-render-provenance-fixture-capacity-protection";
export function attestationInputs(root: string, capture: string) {
  const source = Buffer.from("flowchart LR\n  A --> B\n", "utf8");
  const inputPath = path.join(root, "flow.request.mmd");
  const outputPath = path.join(root, "flow.svg");
  const runtimePath = path.join(root, "mermaid.js");
  const binaryPath = path.join(root, "krr");
  const attestationPath = path.join(root, "flow.cli-attestation.json");
  const artifactDir = path.join(root, "flow.cli-attestation.artifacts");
  const tempRoot = fs.realpathSync(fs.mkdtempSync(path.join(root, "flow-cli-temp-")));
  fs.mkdirSync(artifactDir);
  fs.writeFileSync(inputPath, source);
  fs.writeFileSync(outputPath, '<svg xmlns="http://www.w3.org/2000/svg"/>');
  fs.writeFileSync(runtimePath, "synthetic runtime");
  fs.writeFileSync(binaryPath, "synthetic executable");
  const rawInputPath = path.join(artifactDir, "raw-input.bin");
  const renderSourcePath = path.join(artifactDir, "request-source.mmd");
  const renderInputPath = path.join(artifactDir, "render-input.json");
  const outputArtifactPath = path.join(artifactDir, "output.svg");
  fs.writeFileSync(rawInputPath, source);
  fs.writeFileSync(renderSourcePath, source);
  fs.copyFileSync(outputPath, outputArtifactPath);
  const renderInput = {
    kind: "Mermaid",
    source: source.toString("utf8"),
    config: { vendor_config: null },
    context: { document_id: null, theme: null, theme_fingerprint: null },
    policy: {
      background: null,
      cache_profile: null,
      max_height: null,
      max_width: null,
      padding: null,
    },
  };
  fs.writeFileSync(renderInputPath, JSON.stringify(renderInput));
  const input = recordFile(inputPath);
  const runtime = recordFile(runtimePath);
  const executable = recordFile(binaryPath);
  const output = recordFile(outputPath);
  const rawInput = recordFile(rawInputPath);
  const renderSource = recordFile(renderSourcePath);
  const renderInputFile = recordFile(renderInputPath);
  const outputArtifact = recordFile(outputArtifactPath);
  const bindings = { input, runtime, executable };
  const token = "attempt-contract-token";
  const expected: CliAttestationExpected = {
    cliAttemptToken: token,
    pid: 31415,
    inputPath,
    inputSha256: input.sha256,
    binarySha256: executable.sha256,
    runtimeSha256: runtime.sha256,
    outputSvgSha256: output.sha256,
    cliAttestationSha256: null,
    actualRenderSourceSha256: sha256(source),
    tempRoot,
  };
  const attestation = {
    schema: "katana-native-render-attestation-v1",
    status: "output-written",
    accepted: false,
    actualExit: null,
    requiresExternalExitEvidence: true,
    attemptToken: token,
    pid: expected.pid,
    inputFormat: "diagram-source",
    actualRenderSourceSha256: sha256(source),
    cwd: path.resolve(process.cwd()),
    tempDir: tempRoot,
    cliVersion: "0.4.0",
    runtimeMetadata: {
      declaredRuntime: { name: "Mermaid.js", version: "12.1.0", checksum: runtime.sha256 },
      profile: {
        id: "katana-mermaid",
        description:
          capture === "optional string profile description" ? "Mermaid default renderer" : null,
      },
    },
    diagnostics: { warnings: [], errors: [] },
    scope:
      "CLI RenderInput boundary; vendor prepared source/config and cache branch are not observed",
    input,
    runtime,
    executable,
    output,
    artifacts: {
      rawInput,
      renderSource,
      renderInput: renderInputFile,
      output: outputArtifact,
    },
    actualRenderInput: renderInput,
    bindingsBefore: bindings,
    bindingsAfter: bindings,
  };
  fs.writeFileSync(attestationPath, JSON.stringify(attestation));
  expected.cliAttestationSha256 = fileSha256(attestationPath);

  return {
    source,
    outputPath,
    runtimePath,
    binaryPath,
    attestationPath,
    runtime,
    token,
    expected,
    attestation,
  };
}
