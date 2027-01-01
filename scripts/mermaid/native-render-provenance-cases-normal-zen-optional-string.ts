import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileSha256, type JsonValue } from "./mermaid-pair-manifest";
import { validateCliAttestation } from "./native-render-provenance";
import { attestationInputs } from "./render-provenance-attestation-inputs";
import { malformedAttestations } from "./render-provenance-invalid-attestations";
export function registerNormalZenOptionalString(): void {
  test.each(["normal", "zen", "optional string profile description"] as const)(
    "CLI attestation accepts %s RenderOutput metadata and rejects malformed fields",
    (capture) => {
      const root = fs.realpathSync(
        fs.mkdtempSync(path.join(os.tmpdir(), "katana-cli-attestation-")),
      );
      try {
        const context1 = attestationInputs(root, capture);
        const {
          attestationPath,
          expected,
          source,
          outputPath,
          runtimePath,
          binaryPath,
          runtime,
          attestation,
          token,
        } = context1;

        expect(() =>
          validateCliAttestation(
            attestationPath,
            expected,
            source,
            outputPath,
            runtimePath,
            binaryPath,
          ),
        ).not.toThrow();

        for (const [label, mutate] of malformedAttestations(runtime)) {
          const candidate = JSON.parse(JSON.stringify(attestation)) as { [key: string]: JsonValue };
          mutate(candidate);
          fs.writeFileSync(attestationPath, JSON.stringify(candidate));
          expected.cliAttestationSha256 = fileSha256(attestationPath);
          let rejected = false;
          try {
            validateCliAttestation(
              attestationPath,
              expected,
              source,
              outputPath,
              runtimePath,
              binaryPath,
            );
          } catch {
            rejected = true;
          }
          if (!rejected) throw new Error(`Accepted malformed CLI RenderOutput field: ${label}`);
        }
        fs.writeFileSync(attestationPath, JSON.stringify(attestation));
        expected.cliAttestationSha256 = fileSha256(attestationPath);

        attestation.attemptToken = "different-attempt";
        fs.writeFileSync(attestationPath, JSON.stringify(attestation));
        expect(() =>
          validateCliAttestation(
            attestationPath,
            expected,
            source,
            outputPath,
            runtimePath,
            binaryPath,
          ),
        ).toThrow("CLI render attestation does not prove the fixed canonical source/output");
        attestation.attemptToken = token;
        fs.writeFileSync(attestationPath, JSON.stringify(attestation));
        expected.cliAttestationSha256 = fileSha256(attestationPath);
        fs.appendFileSync(outputPath, "tampered");
        expect(() =>
          validateCliAttestation(
            attestationPath,
            expected,
            source,
            outputPath,
            runtimePath,
            binaryPath,
          ),
        ).toThrow("CLI output bytes differ from CLI attestation");
      } finally {
        fs.rmSync(root, { recursive: true, force: true });
      }
    },
  );
}
