import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
export function withGitRepository(action: (root: string) => void): void {
  const root = fs.realpathSync(
    fs.mkdtempSync(path.join(os.tmpdir(), "krr-native-source-manifest-")),
  );
  try {
    git(root, ["init", "--quiet"]);
    git(root, ["config", "user.email", "krr-test@example.invalid"]);
    git(root, ["config", "user.name", "KRR test"]);
    action(root);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}
export function git(root: string, args: string[]): string {
  return execFileSync("git", args, { cwd: root, encoding: "utf8" });
}
export function runNativeSourceManifestCli(args: string[]) {
  return Bun.spawnSync(["bun", path.join(import.meta.dir, "native-source-manifest.ts"), ...args]);
}
export function commitFiles(root: string, files: string[]): void {
  git(root, ["add", "--", ...files]);
  git(root, ["commit", "-m", "initial", "--quiet"]);
}
