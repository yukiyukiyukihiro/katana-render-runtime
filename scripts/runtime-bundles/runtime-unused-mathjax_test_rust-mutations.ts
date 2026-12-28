import type { inspectMathJaxRustFacts } from "./runtime-unused-mathjax";

type RustFacts = ReturnType<typeof inspectMathJaxRustFacts>;
type Mutation = (value: RustFacts) => void;

export const mathJaxRustFactMutations: readonly [string, Mutation][] = [
  ["schema", (value) => Reflect.set(value, "schema", "forged")],
  [
    "fact ID",
    (value) => {
      const fact = value.facts[0];
      if (!fact) throw new Error("missing fact fixture");
      fact.id = "forged";
    },
  ],
  [
    "default materializer fact",
    (value) => {
      value.facts = value.facts.filter((fact) => fact.id !== "default-materializer");
    },
  ],
  [
    "input inventory",
    (value) => {
      delete value.inputSha256["Cargo.lock"];
    },
  ],
  [
    "fact path",
    (value) => {
      const fact = value.facts[0];
      if (!fact) throw new Error("missing fact fixture");
      fact.path = "forged.rs";
    },
  ],
  [
    "fact span",
    (value) => {
      const fact = value.facts[0];
      if (!fact) throw new Error("missing fact fixture");
      fact.range.lineStart = 0;
    },
  ],
  [
    "reversed fact range",
    (value) => {
      const fact = value.facts.find((item) => item.id === "default-materializer");
      if (!fact) throw new Error("missing materializer fact fixture");
      [fact.range.lineStart, fact.range.lineEnd] = [fact.range.lineEnd, fact.range.lineStart];
      [fact.range.columnStart, fact.range.columnEnd] = [
        fact.range.columnEnd,
        fact.range.columnStart,
      ];
    },
  ],
  [
    "out-of-file fact range",
    (value) => {
      const fact = value.facts.find((item) => item.id === "default-materializer");
      if (!fact) throw new Error("missing materializer fact fixture");
      fact.range.lineStart = 999_999;
      fact.range.lineEnd = 999_999;
      fact.range.columnStart = 1;
      fact.range.columnEnd = 2;
    },
  ],
  [
    "source pin",
    (value) => {
      value.inputSha256["Cargo.lock"] = "0".repeat(64);
    },
  ],
  [
    "shared read helper omitted",
    (value) => {
      delete value.inputSha256["crates/katana-render-runtime/src/markdown/runtime_assets.rs"];
    },
  ],
  [
    "shared byte resource omitted",
    (value) => {
      delete value.inputSha256["crates/katana-render-runtime/src/resource_bytes.rs"];
    },
  ],
  [
    "shared byte resource hash",
    (value) => {
      value.inputSha256["crates/katana-render-runtime/src/resource_bytes.rs"] = "0".repeat(64);
    },
  ],
  [
    "shared read helper hash",
    (value) => {
      value.inputSha256["crates/katana-render-runtime/src/markdown/runtime_assets.rs"] = "0".repeat(
        64,
      );
    },
  ],
];
