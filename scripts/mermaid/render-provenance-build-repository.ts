import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileSha256 } from "./mermaid-pair-manifest";
import { digestFileRecords } from "./native-build-receipt";
import { capacityReport, sortedRecords } from "./native-render-provenance-fixture-capacity-report";
export function buildRepository() {
  const root = fs.realpathSync(
    fs.mkdtempSync(path.join(os.tmpdir(), "katana-native-build-receipt-")),
  );
  const observerScriptPath = path.join(root, "cargo_observer.py");
  fs.writeFileSync(observerScriptPath, "# synthetic pinned observer code\n");
  const repository = path.join(root, "repo");
  fs.mkdirSync(path.join(repository, "src"), { recursive: true });
  fs.writeFileSync(path.join(repository, "Cargo.lock"), "version = 4\n");
  fs.writeFileSync(
    path.join(repository, "Cargo.toml"),
    '[workspace]\nmembers = ["crates/katana-render-runtime-cli"]\n',
  );
  fs.writeFileSync(path.join(repository, "src/main.rs"), "fn main() {}\n");
  const packageManifestPath = path.join(repository, "crates/katana-render-runtime-cli/Cargo.toml");
  const targetSourcePath = path.join(repository, "crates/katana-render-runtime-cli/src/main.rs");
  fs.mkdirSync(path.dirname(targetSourcePath), { recursive: true });
  fs.writeFileSync(packageManifestPath, '[package]\nname = "katana-render-runtime-cli"\n');
  fs.writeFileSync(targetSourcePath, "fn main() {}\n");
  execFileSync("git", ["init", "--quiet"], { cwd: repository });
  execFileSync("git", ["add", "Cargo.lock", "Cargo.toml", "src/main.rs", "crates"], {
    cwd: repository,
  });

  const binaryPath = path.join(root, "bin", "krr");
  const runtimePath = path.join(root, "runtime", "mermaid.js");
  const toolPaths = {
    rtk: path.join(root, "toolchain/rtk"),
    just: path.join(root, "toolchain/just"),
    git: path.join(root, "toolchain/git"),
    cargo: path.join(root, "toolchain/cargo"),
    rustc: path.join(root, "toolchain/rustc"),
    rustup: path.join(root, "toolchain/rustup"),
    python3: path.join(root, "toolchain/python3"),
    bash: path.join(root, "toolchain/bash"),
  };
  const cargoPath = toolPaths.cargo;
  const rustcPath = toolPaths.rustc;
  const stdoutPath = path.join(root, "logs", "build.stdout");
  const stderrPath = path.join(root, "logs", "build.stderr");
  for (const filePath of [
    binaryPath,
    runtimePath,
    ...Object.values(toolPaths),
    stdoutPath,
    stderrPath,
  ]) {
    fs.mkdirSync(path.dirname(filePath), { recursive: true });
  }
  fs.writeFileSync(binaryPath, "synthetic binary");
  fs.writeFileSync(runtimePath, "synthetic runtime");
  for (const [name, filePath] of Object.entries(toolPaths))
    fs.writeFileSync(filePath, `synthetic ${name}`);
  fs.writeFileSync(
    stdoutPath,
    `Compiling katana-render-runtime-cli v0.4.0 (${path.join(repository, "crates/katana-render-runtime-cli")})\n`,
  );
  const rawGuard = {
    ...capacityReport(repository),
    cleanup_status: "not-needed",
    removed: [],
  };
  fs.writeFileSync(stderrPath, `${JSON.stringify(rawGuard)}\n`);

  const sourceFiles = [
    path.join(repository, "Cargo.lock"),
    path.join(repository, "Cargo.toml"),
    path.join(repository, "src/main.rs"),
    packageManifestPath,
    targetSourcePath,
  ];
  const sourceRecords = sortedRecords(sourceFiles);
  const sourceDigest = digestFileRecords(sourceRecords);
  const manifestPath = path.join(root, "source-manifest.json");
  fs.writeFileSync(
    manifestPath,
    JSON.stringify({
      schema: "krr-native-build-source-manifest-v1",
      digest: sourceDigest,
      files: sourceRecords,
    }),
  );
  const manifestSha256 = fileSha256(manifestPath);

  return {
    root,
    observerScriptPath,
    repository,
    packageManifestPath,
    targetSourcePath,
    binaryPath,
    runtimePath,
    toolPaths,
    cargoPath,
    rustcPath,
    stdoutPath,
    stderrPath,
    rawGuard,
    sourceRecords,
    sourceDigest,
    manifestPath,
    manifestSha256,
  };
}
