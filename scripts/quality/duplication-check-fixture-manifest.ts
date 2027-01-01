import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { sha256 } from "./duplication-check";
import { fragment } from "./duplication-check-fixture-cli";
import {
  firstText,
  manifestRelativePath,
  resourcesRoot,
  secondText,
} from "./duplication-check-fixture-source-state";
export const assetBytes = "third-party upstream shape code";
export function withManifestFixture(
  run: (fixture: { repo: string; asset: string; helper: string; manifest: string }) => void,
): void {
  const repo = mkdtempSync(path.join(os.tmpdir(), "krr-dup-assets-"));
  const asset = path.join(repo, resourcesRoot, "shapes", "external.js");
  const helper = path.join(repo, "crates/katana-render-runtime/src/owned-helper.js");
  const manifest = path.join(repo, manifestRelativePath);
  mkdirSync(path.dirname(asset), { recursive: true });
  mkdirSync(path.dirname(helper), { recursive: true });
  writeFileSync(asset, assetBytes);
  writeFileSync(helper, "repository-owned helper");
  writeFileSync(
    manifest,
    JSON.stringify({
      version: 1,
      resourcesRoot,
      resources: [
        {
          logicalPath: "shapes/external.js",
          sourceKind: "drawio-shapes",
          byteSize: Buffer.byteLength(assetBytes),
          sha256: sha256(assetBytes),
        },
      ],
    }),
  );
  try {
    run({ repo, asset, helper, manifest });
  } finally {
    rmSync(repo, { recursive: true, force: true });
  }
}
export function exactException() {
  return {
    first: {
      path: "crates/first.rs",
      sha256: sha256(firstText),
      start: { line: 1, column: 1 },
      end: { line: 9, column: 4 },
    },
    second: {
      path: "scripts/second.py",
      sha256: sha256(secondText),
      start: { line: 3, column: 1 },
      end: { line: 11, column: 4 },
    },
    fragmentSha256: sha256(fragment),
    reason: "intentional shared protocol fixture",
  };
}
