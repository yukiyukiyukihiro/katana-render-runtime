import { z } from "zod";
export const NATIVE_WIDTH_HASH_INPUT_PATHS = [
  "crates/katana-render-runtime/src/markdown/mermaid_renderer/mod.rs",
  "crates/katana-render-runtime/src/markdown/mermaid_renderer/js_runtime.rs",
  "crates/katana-render-runtime/src/markdown/mermaid_renderer/render.rs",
] as const;

export const nativeWidthFactsById = {
  "hash-fields": NATIVE_WIDTH_HASH_INPUT_PATHS[0],
  "svg-id-hash-route": NATIVE_WIDTH_HASH_INPUT_PATHS[1],
  "render-cache-hash-route": NATIVE_WIDTH_HASH_INPUT_PATHS[2],
} as const;

export const nativeWidthHashFactsSchema = z.strictObject({
  facts: z.tuple([
    z.strictObject({
      id: z.literal("hash-fields"),
      path: z.literal(NATIVE_WIDTH_HASH_INPUT_PATHS[0]),
    }),
    z.strictObject({
      id: z.literal("svg-id-hash-route"),
      path: z.literal(NATIVE_WIDTH_HASH_INPUT_PATHS[1]),
    }),
    z.strictObject({
      id: z.literal("render-cache-hash-route"),
      path: z.literal(NATIVE_WIDTH_HASH_INPUT_PATHS[2]),
    }),
  ]),
  inputSha256: z.record(z.string().min(1), z.string().regex(/^[a-f0-9]{64}$/u)),
  nativeExecutionVerified: z.literal(false),
  performanceVerified: z.literal(false),
  schema: z.literal("kdr-linter/native-width-hash-facts/v1"),
  status: z.literal("verified"),
});

export type NativeWidthHashFacts = z.infer<typeof nativeWidthHashFactsSchema>;

export interface NativeWidthConsumerFacts {
  nativeWidth: NativeWidthHashFacts;
  classic: import("./runtime-unused-rust-classic").RustClassicScriptFacts;
}
