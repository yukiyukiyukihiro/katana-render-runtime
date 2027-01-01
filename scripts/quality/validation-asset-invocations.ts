import { RUNTIME_QUALITY_LEAVES, shellWords } from "../html/harness-contract-graph";
import { actualRecipeBody } from "./validation-recipe-source";

export const nativeWidthHashHeader =
  "native-width-hash-facts root=REPO_ROOT source_root=REPO_ROOT:";

export const mathJaxFactsRecipe =
  '@CARGO_TARGET_DIR={{quote(root + "/target")}} bun {{quote(root + "/scripts/runtime-bundles/pre-split-mathjax-facts.ts")}} run {{quote(root)}} mathjax {{quote(root)}} {{quote(root + "/tmp/quality/rust-facts-host/current/receipt.json")}}';

export function actualRuntimeAssetTestInvocations(): string[][] {
  return [
    actualRecipeBody("runtime-asset-script-preflight-run"),
    actualRecipeBody("runtime-asset-script-other-run"),
    ...RUNTIME_QUALITY_LEAVES.map(([id]) => actualRecipeBody(`${id}-run`)),
  ]
    .join("\n")
    .split("\n")
    .flatMap((line): string[][] => {
      const words = shellWords(line);
      const bun = words.indexOf("bun");
      if (bun < 0 || words[bun + 1] !== "test") return [];
      return [
        words
          .filter((word) => /\.(?:tsx?|jsx?)$/.test(word))
          .map((word) => word.replace(/^\.\//, "")),
      ];
    });
}

export function actualRuntimeAssetUnitPaths(): string[] {
  const paths = [
    ...actualRuntimeAssetTestInvocations().flat(),
    ...actualRecipeBody("runtime-unused-script-regression-run")
      .split("\n")
      .flatMap((line) => {
        const words = shellWords(line);
        const bun = words.indexOf("bun");
        return bun < 0 || words[bun + 1] !== "test"
          ? []
          : words
              .filter((word) => /\.(?:tsx?|jsx?)$/.test(word))
              .map((word) => word.replace(/^\.\//, ""));
      }),
  ];
  return [...new Set(paths)].sort();
}

export const fixtureBunModules = [
  "scripts/quality/duplication-check-cases-ambient-local-cannot-suppress.ts",
  "scripts/quality/duplication-check-cases-archives-compressed-probe-final.ts",
  "scripts/quality/duplication-check-cases-excludes-physically-empty-sources.ts",
  "scripts/quality/duplication-check-cases-gate-cli-arguments-keeps.ts",
  "scripts/quality/duplication-check-cases-keeps-short-owned-sources.ts",
  "scripts/quality/duplication-check-cases-root-value-type-typeof.ts",
  "scripts/quality/duplication-check-cases-source-changes-paths-escaping.ts",
  "scripts/quality/duplication-check-cases-unknown-manifest-fields-escaping.ts",
  "scripts/quality/duplication-check-cases-validates-actual-inventory-probe.ts",
  "scripts/quality/duplication-check-fixture-cli.ts",
  "scripts/runtime-bundles/parser-body-onload-generation-cases-artifact-generated-generate.ts",
  "scripts/runtime-bundles/parser-body-onload-generation-cases-captured-uncurried-methods-survive.ts",
  "scripts/runtime-bundles/parser-body-onload-generation-cases-exact-byte-whitespace-comments.ts",
  "scripts/runtime-bundles/parser-body-onload-generation-cases-valid-wire-calls-compile.ts",
] as const;
