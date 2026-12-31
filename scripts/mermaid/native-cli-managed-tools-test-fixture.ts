import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { sha256 } from "./mermaid-pair-manifest";
import { writeFile } from "./native-classic-capture-test-fixture";
import type { ReaderFiles } from "./native-cli-managed-source-test-fixture";

export function toolPin(file: string) {
  const canonicalPath = fs.realpathSync(file);
  // Bun などの大きな実行ファイルをテストの準備中にまるごと保持しない。
  const hash = createHash("sha256");
  const buffer = Buffer.allocUnsafe(64 * 1024);
  const fd = fs.openSync(canonicalPath, "r");
  let size = 0;
  try {
    for (;;) {
      const count = fs.readSync(fd, buffer, 0, buffer.length, null);
      if (count === 0) break;
      hash.update(buffer.subarray(0, count));
      size += count;
    }
  } finally {
    fs.closeSync(fd);
  }
  return { path: canonicalPath, sha256: hash.digest("hex"), size };
}

let runningBunPin: ReturnType<typeof toolPin> | undefined;

function createJustDispatcher(root: string, enabled: boolean, nativeJustPath: string) {
  if (!enabled) return undefined;
  fs.chmodSync(nativeJustPath, 0o700);
  const dispatcherPath = path.join(root, "tmp/toolchain/bin/just-dispatcher.py");
  fs.mkdirSync(path.dirname(dispatcherPath), { recursive: true });
  const dispatcher = writeFile(dispatcherPath, "unit Just dispatcher");
  fs.chmodSync(dispatcher.path, 0o700);
  const aliasPath = path.join(path.dirname(dispatcher.path), "just");
  fs.symlinkSync(dispatcher.path, aliasPath);
  return {
    path: aliasPath,
    resolvedPath: dispatcher.path,
    sha256: sha256(fs.readFileSync(dispatcher.path)),
    resolutionArgv: [aliasPath, "--evaluate", "NATIVE_JUST_EXECUTABLE"],
  };
}

export function readerTool(save: ReaderFiles["save"], name: string) {
  return save(`tmp/toolchain/${name}`, `unexecuted unit ${name} data`);
}

export function lsofPin() {
  return toolPin(process.platform === "darwin" ? "/usr/sbin/lsof" : "/usr/bin/lsof");
}

export function prepareReaderTools({ root, save }: ReaderFiles, withJustDispatcher: boolean) {
  const tools = Object.fromEntries(
    ["cargo", "rustc", "rtk", "just", "git", "bash"].map((name) => [name, readerTool(save, name)]),
  );
  const nativeJust = tools.just;
  if (nativeJust === undefined) throw new Error("Unit native Just fixture missing");
  const python = process.env.PATH?.split(path.delimiter)
    .map((base) => path.join(base, "python3"))
    .find((file) => fs.existsSync(file) && (fs.statSync(file).mode & 0o111) !== 0);
  if (python === undefined) throw new Error("Unit PATH python3 unavailable");
  tools.python3 = toolPin(python);
  // 起動済みBunの期待値だけを共有し、検証側は毎回実ファイルを読み直す。
  runningBunPin ??= toolPin(process.execPath);
  tools.bun = { ...runningBunPin };
  tools.lsof = lsofPin();
  const git = process.env.PATH?.split(path.delimiter)
    .map((base) => path.join(base, "git"))
    .find((file) => fs.existsSync(file) && (fs.statSync(file).mode & 0o111) !== 0);
  if (git === undefined) throw new Error("Unit actual Git unavailable");
  tools.git = toolPin(git);
  const tool = (name: string) => {
    const pin = tools[name];
    if (pin === undefined) throw new Error("unit tool missing");
    return pin;
  };
  const rustup = save("tmp/toolchain/bin/rustup", "unexecuted unit Rustup dispatcher");
  fs.chmodSync(rustup.path, 0o700);
  const launcherDirectory = path.dirname(rustup.path);
  fs.chmodSync(tool("rtk").path, 0o700);
  fs.symlinkSync(tool("rtk").path, path.join(launcherDirectory, "rtk"));
  const toolLauncher = (name: "cargo" | "rustc") => {
    const launcher = path.join(launcherDirectory, name);
    fs.symlinkSync(rustup.path, launcher);
    return {
      path: launcher,
      resolvedPath: rustup.path,
      sha256: sha256(fs.readFileSync(rustup.path)),
      resolutionArgv: [rustup.path, "which", name],
    };
  };
  const justLauncher = createJustDispatcher(root, withJustDispatcher, nativeJust.path);
  const toolLaunchers = {
    cargo: toolLauncher("cargo"),
    rustc: toolLauncher("rustc"),
    ...(justLauncher === undefined ? {} : { just: justLauncher }),
  };
  return { tools, tool, toolLaunchers, python, launcherDirectory };
}
