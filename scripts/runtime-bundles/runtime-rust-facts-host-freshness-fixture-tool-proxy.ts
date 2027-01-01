import fs from "node:fs";
import path from "node:path";
import { fixture as hostFixture } from "./runtime-rust-facts-host_test";
import { currentRustFactsHostInputs } from "./runtime-rust-facts-host-inputs";
export const fixtureParents = new Set<string>();
export function fixture(nested = false) {
  const value = hostFixture(nested);
  fixtureParents.add(nested ? path.dirname(path.dirname(value.root)) : path.dirname(value.root));
  return value;
}
export function repin(f: ReturnType<typeof fixture>) {
  f.value.inputs = currentRustFactsHostInputs(f.root, f.metadata, f.value.inputs.tools);
  fs.writeFileSync(f.receipt, JSON.stringify(f.value));
}
export function input(f: ReturnType<typeof fixture>, relative: string, value: string) {
  const file = path.join(f.root, relative);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, value);
  return file;
}
export function toolProxy(rustup: string, name: "cargo" | "rustc", kind: string) {
  const file = path.join(path.dirname(rustup), name);
  if (kind === "symlink") fs.symlinkSync(rustup, file);
  else if (kind === "hardlink") fs.linkSync(rustup, file);
  else if (kind === "copy") fs.copyFileSync(rustup, file);
  else fs.writeFileSync(file, `direct system ${name}`, { mode: 0o755 });
}
export const selectedRtk = Bun.which("rtk");
