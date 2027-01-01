import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { z } from "zod";
import { sha256 } from "./mermaid-pair-manifest";
import type { ManagedReceipt } from "./native-cli-managed-build-schema";
import { parseManagedJson } from "./native-cli-managed-json";
import { requireBound } from "./native-cli-managed-process";

const CONTROL_MANIFEST_NAME = "scripts/mermaid/native-cli-managed-control-inputs.json";
const managedControlManifestSchema = z
  .object({
    schema: z.literal("krr-native-cli-managed-control-inputs-v1"),
    control: z.array(z.string().min(1)).length(192),
  })
  .strict();
export function parseManagedControlManifest(serialized: string): readonly string[] {
  const control = managedControlManifestSchema.parse(
    parseManagedJson(serialized, "managed control inventory"),
  ).control;
  if (
    new Set(control).size !== control.length ||
    control.some(
      (name) =>
        !/^[A-Za-z0-9_./-]+$/.test(name) ||
        path.posix.isAbsolute(name) ||
        name.split("/").some((part) => part === "" || part === "." || part === ".."),
    ) ||
    !control.includes(CONTROL_MANIFEST_NAME)
  ) {
    throw new Error("managed control inventory is not canonical");
  }
  return control;
}
export const managedControlNames = parseManagedControlManifest(
  fs.readFileSync(
    path.join(
      path.dirname(fileURLToPath(import.meta.url)),
      "native-cli-managed-control-inputs.json",
    ),
    "utf8",
  ),
);
export const guardCodeNames = managedControlNames
  .filter((name) => name.startsWith("scripts/build/"))
  .map((name) => path.posix.basename(name));
export const emptySelectors = [
  "KRR_BUILD_RECEIPT",
  "MERMAID_RASTER_SESSION_CONFIG",
  "MERMAID_RASTER_SESSION_CONFIG_SHA",
  "MERMAID_RASTER_BINDING_CONFIG",
  "MERMAID_RASTER_BINDING_CONFIG_SHA",
];
export function verifyJustLauncher(root: string, snapshot: ManagedReceipt["snapshotAfter"]): void {
  const tool = snapshot.tools.just;
  const launcher = snapshot.toolLaunchers.just;
  if (launcher === undefined) {
    requireBound(
      path.basename(tool.path) === "just" && fs.realpathSync(tool.path) === tool.path,
      "legacy just invocation is not canonical",
    );
    return;
  }
  const stat = fs.statSync(launcher.path);
  requireBound(
    stat.isFile() && (stat.mode & 0o111) !== 0,
    "logical just launcher is not executable",
  );
  const justfile = snapshot.source.find(
    (pin) => pin.path.toLowerCase() === path.join(root, "justfile").toLowerCase(),
  );
  if (justfile === undefined) throw new Error("tracked Justfile pin is absent");
  const declaration = "NATIVE_JUST_EXECUTABLE := just_executable()";
  requireBound(
    fs
      .readFileSync(justfile.path, "utf8")
      .split(/\r?\n/)
      .filter((line) => line.trim() === declaration).length === 1,
    "Just executable declaration is not uniquely source-bound",
  );
  requireBound(
    path.basename(launcher.path) === "just" &&
      fs.realpathSync(launcher.path) === launcher.resolvedPath &&
      sha256(fs.readFileSync(launcher.resolvedPath)) === launcher.sha256 &&
      fs.realpathSync(tool.path) === tool.path,
    "logical just launcher identity differs",
  );
}
