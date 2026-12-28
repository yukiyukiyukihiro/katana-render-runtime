import { execFileSync } from "node:child_process";
import path from "node:path";
import { z } from "zod";

// 分離前のソースを検証する両経路で、現行の解析器と位置情報の要件を揃える。
export const rustFactParserSchema = z.strictObject({
  crate: z.literal("syn"),
  resolvedVersion: z.literal("3.0.11"),
  features: z.tuple([z.literal("full"), z.literal("visit")]),
  spanLocations: z.literal(true),
});

let original: Readonly<Record<string, string>> | undefined;

// 旧構成の変異テストでだけ使う。現行の製品検査は公開クレートを直接検証する。
export function preSplitRust(name: string): string {
  if (!original) {
    const raw = execFileSync("python3", ["scripts/release/pre_split_rust_inputs.py"], {
      cwd: path.resolve(import.meta.dir, "../.."),
      encoding: "utf8",
      maxBuffer: 8 * 1024 * 1024,
    });
    original = Object.freeze(z.record(z.string(), z.string()).parse(JSON.parse(raw)));
  }
  if (!Object.hasOwn(original, name)) throw new Error(`Unknown pre-split Rust fixture: ${name}`);
  const source = original[name];
  if (typeof source !== "string") throw new Error(`Missing pre-split Rust fixture: ${name}`);
  return source;
}

// 旧パスを持つ隔離fixture用。現行のKRR検査では公開版の入力を使う。
export function preSplitMermaidFixture(name: string): string | undefined {
  return name.startsWith("crates/katana-render-runtime/src/markdown/mermaid_renderer/") &&
    name.endsWith(".rs")
    ? preSplitRust(name)
    : undefined;
}
