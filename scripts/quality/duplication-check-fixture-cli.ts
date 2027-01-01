import { expect } from "bun:test";
import {
  copyFileSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  realpathSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import os from "node:os";
import path from "node:path";
import { sha256 } from "./duplication-check";
import {
  firstPath,
  resourcesRoot,
  secondPath,
  sourceState,
} from "./duplication-check-fixture-source-state";
export function withDuplicationCliFixture(
  run: (fixture: { repo: string; protectedFiles: string[]; output: string }) => void,
): void {
  const fixture = realpathSync(mkdtempSync(path.join(os.tmpdir(), "krr-dup-cli-")));
  const quality = path.join(fixture, "scripts/quality");
  const output = path.join(fixture, "tmp/quality/duplication");
  const resources = path.join(fixture, resourcesRoot);
  const nodeModules = path.resolve(import.meta.dir, "../../node_modules");
  mkdirSync(quality, { recursive: true });
  mkdirSync(output, { recursive: true });
  mkdirSync(resources, { recursive: true });
  for (const source of [
    "duplication-check.ts",
    "duplication-check-inventory-report.ts",
    "duplication-check-run-jscpd.ts",
    "duplication-check-statistics.ts",
    "duplication-check-unapproved-clones.ts",
    "duplication-check-verified-third-party-javascript.ts",
    "duplication-schema.ts",
    "owned-source-inventory.ts",
  ]) {
    copyFileSync(path.join(import.meta.dir, source), path.join(quality, source));
    expect(sha256(readFileSync(path.join(quality, source)))).toBe(
      sha256(readFileSync(path.join(import.meta.dir, source))),
    );
  }
  const drawio = path.join(fixture, "scripts/drawio");
  mkdirSync(drawio, { recursive: true });
  for (const source of ["resource-common.ts", "resource-image-validation.ts"]) {
    const original = path.join(import.meta.dir, "../drawio", source);
    const copied = path.join(drawio, source);
    copyFileSync(original, copied);
    expect(sha256(readFileSync(copied))).toBe(sha256(readFileSync(original)));
  }
  symlinkSync(nodeModules, path.join(fixture, "node_modules"), "dir");
  const policy = path.join(quality, "duplication-policy.json");
  const manifest = path.join(resources, "drawio-resource-manifest.json");
  const reportPath = path.join(output, "report.json");
  writeFileSync(policy, JSON.stringify(sourceState().policy));
  writeFileSync(manifest, JSON.stringify({ version: 1, resourcesRoot, resources: [] }));
  writeFileSync(reportPath, JSON.stringify(report()));
  const protectedFiles = [policy, manifest, reportPath];
  try {
    run({ repo: fixture, protectedFiles, output });
  } finally {
    rmSync(fixture, { recursive: true, force: true });
  }
}
export function protectedFileSnapshot(files: string[], output: string): string[] {
  const inputHashes = files.map((file) => `${path.basename(file)}:${sha256(readFileSync(file))}`);
  const reports: string[] = [];
  function visit(directory: string): void {
    const entries = readdirSync(directory, { withFileTypes: true }).sort((left, right) =>
      left.name.localeCompare(right.name),
    );
    for (const entry of entries) {
      const absolute = path.join(directory, entry.name);
      const relative = path.relative(output, absolute);
      if (entry.isDirectory()) {
        reports.push(`directory:${relative}`);
        visit(absolute);
      } else reports.push(`${relative}:${sha256(readFileSync(absolute))}`);
    }
  }
  visit(output);
  return [...inputHashes, ...reports];
}
export function runDuplicationCli(repo: string, args: string[]): ReturnType<typeof Bun.spawnSync> {
  const script = path.join(repo, "scripts/quality/duplication-check.ts");
  return Bun.spawnSync([process.execPath, script, ...args], { cwd: repo });
}
export const fragment = "the exact duplicated fragment";
export function report(clones = 0, firstName = firstPath) {
  return {
    duplicates:
      clones === 0
        ? []
        : [
            {
              firstFile: {
                name: firstName,
                start: 1,
                end: 9,
                startLoc: { line: 1, column: 1 },
                endLoc: { line: 9, column: 4 },
              },
              secondFile: {
                name: secondPath,
                start: 3,
                end: 11,
                startLoc: { line: 3, column: 1 },
                endLoc: { line: 11, column: 4 },
              },
              fragment,
              format: "rust",
              lines: 9,
              tokens: 80,
            },
          ],
    statistics: {
      total: { sources: 2, clones },
      formats: {
        rust: { sources: 1, clones },
        typescript: { sources: 0, clones: 0 },
        javascript: { sources: 0, clones: 0 },
        python: { sources: 1, clones: 0 },
      },
    },
  };
}
