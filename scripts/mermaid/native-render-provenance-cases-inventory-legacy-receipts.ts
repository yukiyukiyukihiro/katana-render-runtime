import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { FixtureRepository } from "./diagram_update_fixtures";
import { requireNativeRenderInventory } from "./native-render-provenance";
export function registerInventoryLegacyReceipts(): void {
  test("native render inventory rejects legacy receipts and duplicate or unbound temp roots", () => {
    const root = fs.mkdtempSync(path.join(os.tmpdir(), "katana-native-render-temp-binding-"));
    try {
      const fixtureDir = path.join(root, "fixtures");
      const svgDir = path.join(root, "rendered");
      fs.mkdirSync(fixtureDir);
      fs.mkdirSync(svgDir);
      fs.writeFileSync(
        path.join(fixtureDir, "flow.md"),
        "# Flow\n\n```mermaid\nflowchart LR\n  A --> B\n```\n",
      );
      const fixture = new FixtureRepository(fixtureDir).read("flow.md");
      const tempRoot = fs.realpathSync(fs.mkdtempSync(path.join(svgDir, "flow.temp-")));
      const row = (slug: string, attestedTempDir = tempRoot) => ({
        slug,
        markdownPath: path.join(fixtureDir, "flow.md"),
        inputMarkdownSha256: "0".repeat(64),
        inputPath: path.join(svgDir, `${slug}.request.mmd`),
        inputSha256: "0".repeat(64),
        inputSha256After: "0".repeat(64),
        originalFenceSourceSha256: "0".repeat(64),
        canonicalSourceSha256: "0".repeat(64),
        sourceAdapterPolicy: "mermaid-fence-lines-v1",
        sourceParserSha256Before: "0".repeat(64),
        sourceParserSha256After: "0".repeat(64),
        binaryPath: "/bin/krr",
        binarySha256Before: "0".repeat(64),
        binarySha256: "0".repeat(64),
        binarySha256After: "0".repeat(64),
        runtimePath: "/runtime/mermaid.js",
        runtimeSha256: "0".repeat(64),
        buildReceiptSha256: "0".repeat(64),
        cliAttemptToken: slug,
        argv: ["/bin/krr"],
        pid: 123,
        exitStatus: 0,
        signal: null,
        spawnError: null,
        stdoutPath: `${slug}.stdout.log`,
        stdoutSha256: "0".repeat(64),
        stderrPath: `${slug}.stderr.log`,
        stderrSha256: "0".repeat(64),
        outputPath: `${slug}.svg`,
        outputSvgSha256: "0".repeat(64),
        inputMarkdownSha256After: "0".repeat(64),
        cliAttestationPath: `${slug}.cli-attestation.json`,
        cliAttestationSha256: "0".repeat(64),
        tempRoot,
        attestedTempDir,
        actualRenderSourceSha256: "0".repeat(64),
        cliActualRenderInput: null,
        renderError: null,
      });
      const bindingsPath = path.join(svgDir, "render-bindings.json");
      fs.writeFileSync(
        bindingsPath,
        JSON.stringify({
          schema: "katana-mermaid-native-render-bindings-v1",
          status: "completed",
          referenceMode: "strictVendorOriginal",
          referenceScope: "formal",
          diagnosticOnly: true,
          accepted: false,
          formalAccepted: false,
          rows: [],
          skippedEmpty: [],
        }),
      );
      expect(() => requireNativeRenderInventory(bindingsPath, [fixture], svgDir)).toThrow(
        "Native render bindings have an unsupported schema or status",
      );

      const receipt = {
        schema: "katana-mermaid-native-render-bindings-v1",
        status: "completed",
        referenceMode: "strictVendorOriginal",
        referenceScope: "formal",
        diagnosticOnly: true,
        accepted: false,
        formalAccepted: false,
        effectiveVendorConfigObserved: false,
        vendorCacheBranchObserved: false,
        externalRuntimeConfigObserved: false,
        rows: [row("flow"), row("flow-copy")],
        skippedEmpty: [],
        renderConcurrency: 2,
        errors: [],
      };
      fs.writeFileSync(bindingsPath, JSON.stringify(receipt));
      expect(() => requireNativeRenderInventory(bindingsPath, [fixture], svgDir)).toThrow(
        "Native render bindings contain duplicate CLI temporary directories",
      );

      receipt.rows[1] = row("flow-copy", path.join(svgDir, "different-temp"));
      fs.writeFileSync(bindingsPath, JSON.stringify(receipt));
      expect(() => requireNativeRenderInventory(bindingsPath, [fixture], svgDir)).toThrow(
        "Native render bindings contain an unbound CLI temporary directory",
      );
    } finally {
      fs.rmSync(root, { recursive: true, force: true });
    }
  });
}
