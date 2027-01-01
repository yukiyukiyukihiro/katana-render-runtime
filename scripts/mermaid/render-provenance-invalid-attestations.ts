import fs from "node:fs";
import os from "node:os";
import type { JsonValue } from "./mermaid-pair-manifest";
export function malformedAttestations(runtime: {
  sha256: string;
}): Array<[string, (candidate: { [key: string]: JsonValue }) => void]> {
  return [
    [
      "scalar declared runtime",
      (candidate) => {
        candidate.runtimeMetadata = {
          declaredRuntime: "Mermaid.js",
          profile: { id: "katana-mermaid", description: null },
        };
      },
    ],
    [
      "missing runtime name",
      (candidate) => {
        candidate.runtimeMetadata = {
          declaredRuntime: { version: "12.1.0", checksum: runtime.sha256 },
          profile: { id: "katana-mermaid", description: null },
        };
      },
    ],
    [
      "missing checksum",
      (candidate) => {
        candidate.runtimeMetadata = {
          declaredRuntime: { name: "Mermaid.js", version: "12.1.0" },
          profile: { id: "katana-mermaid", description: null },
        };
      },
    ],
    [
      "nullable checksum",
      (candidate) => {
        candidate.runtimeMetadata = {
          declaredRuntime: { name: "Mermaid.js", version: "12.1.0", checksum: null },
          profile: { id: "katana-mermaid", description: null },
        };
      },
    ],
    [
      "mismatched checksum",
      (candidate) => {
        candidate.runtimeMetadata = {
          declaredRuntime: {
            name: "Mermaid.js",
            version: "12.1.0",
            checksum: "0".repeat(64),
          },
          profile: { id: "katana-mermaid", description: null },
        };
      },
    ],
    [
      "scalar profile",
      (candidate) => {
        candidate.runtimeMetadata = {
          declaredRuntime: {
            name: "Mermaid.js",
            version: "12.1.0",
            checksum: runtime.sha256,
          },
          profile: "katana-mermaid",
        };
      },
    ],
    [
      "invalid profile description",
      (candidate) => {
        candidate.runtimeMetadata = {
          declaredRuntime: {
            name: "Mermaid.js",
            version: "12.1.0",
            checksum: runtime.sha256,
          },
          profile: { id: "katana-mermaid", description: 1 },
        };
      },
    ],
    [
      "missing profile description",
      (candidate) => {
        candidate.runtimeMetadata = {
          declaredRuntime: {
            name: "Mermaid.js",
            version: "12.1.0",
            checksum: runtime.sha256,
          },
          profile: { id: "katana-mermaid" },
        };
      },
    ],
    [
      "mismatched temporary directory",
      (candidate) => {
        candidate.tempDir = fs.realpathSync(os.tmpdir());
      },
    ],
    [
      "legacy diagnostics array",
      (candidate) => {
        candidate.diagnostics = [];
      },
    ],
    [
      "non-string warning",
      (candidate) => {
        candidate.diagnostics = { warnings: [1], errors: [] };
      },
    ],
    [
      "missing errors array",
      (candidate) => {
        candidate.diagnostics = { warnings: [] };
      },
    ],
  ];
}
