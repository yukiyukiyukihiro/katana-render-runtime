import path from "node:path";
import { z } from "zod";
export const hostFileRecordSchema = z.strictObject({
  path: z.string().min(1),
  sha256: z.string().regex(/^[a-f0-9]{64}$/u),
  size: z.number().int().nonnegative(),
});
export const hostBinaryRecordSchema = hostFileRecordSchema.extend({
  mode: z.number().int().nonnegative(),
});
export const hostBuildOutputRecordSchema = hostFileRecordSchema.extend({
  device: z.string().regex(/^\d+$/u),
  inode: z.string().regex(/^\d+$/u),
  mode: z.number().int().nonnegative(),
  mtimeNs: z.string().regex(/^\d+$/u),
  ctimeNs: z.string().regex(/^\d+$/u),
});
const hostToolSchema = z.strictObject({
  launcher: hostFileRecordSchema,
  executable: hostFileRecordSchema,
});
const hostJustToolSchema = hostToolSchema.extend({ invocationPath: z.string().optional() });
export const hostInputsSchema = z.strictObject({
  files: z.array(hostFileRecordSchema).min(1),
  tools: z.strictObject({
    just: hostJustToolSchema,
    cargo: hostToolSchema,
    rustc: hostToolSchema,
    python3: hostToolSchema,
    bun: hostToolSchema,
    rtk: hostToolSchema.nullable(),
  }),
  environmentSha256: z.string().regex(/^[a-f0-9]{64}$/u),
});
export const hostProcessSchema = z.strictObject({
  argv: z.array(z.string()).min(1),
  cwd: z.string(),
  exitCode: z.number().int().nullable(),
  signal: z.union([z.string(), z.number().int().positive()]).nullable(),
  error: z.string().nullable(),
  stdout: hostFileRecordSchema,
  stderr: hostFileRecordSchema,
});
export type RustFactsHostMode = "mathjax" | "native-width" | "classic" | "macho-noso";
export function rustFactsHostBinaryPath(root: string): string {
  return (
    path.join(root, "target/debug/mathjax_consumer_facts") +
    (process.platform === "win32" ? ".exe" : "")
  );
}
