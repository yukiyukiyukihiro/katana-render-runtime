import { expect, test } from "bun:test";
import { createHash } from "node:crypto";
import fs from "node:fs";
import { SourceMapGenerator } from "source-map-js";
import { z } from "zod";
import { runtimeBundleChecksum } from "./runtime-bundle-checksum";
import {
  type ClassicGenerationEvidence,
  classicGenerationEvidenceSchema,
} from "./runtime-bundle-types";
import { verifyClassicGeneration } from "./runtime-classic-generation";
import {
  evidencePath,
  requireCompleteClassicBundles,
  type SourceInventory,
} from "./runtime-classic-generation-fixture-callee-annotation";
export function registerEvidencePathUndefinedActual(): void {
  if (evidencePath === undefined) {
    test.skip("actual completed four-bundle evidence input was not provided", () => {});
  } else {
    const bundles = z
      .array(
        z.object({
          definition: z.object({ name: z.string(), outputFile: z.string() }),
          content: z.string(),
          checksum: z.string(),
          classicGeneration: z.unknown().optional(),
        }),
      )
      .parse(JSON.parse(fs.readFileSync(evidencePath, "utf8")));
    test("actual completed producer evidence retains all four names and separate module scope", () => {
      expect(bundles.map((bundle) => bundle.definition.name)).toEqual([
        "mermaid",
        "drawio",
        "zenuml",
        "mathjax",
      ]);
      expect(bundles[3]?.classicGeneration).toBeUndefined();
      for (const bundle of bundles)
        expect(runtimeBundleChecksum(bundle.content)).toBe(bundle.checksum);
    });
    for (const bundle of requireCompleteClassicBundles(bundles)) {
      test(`actual completed ${bundle.definition.name} evidence verifies same-pass maps and decoded bytes`, async () => {
        const evidence = classicGenerationEvidenceSchema.parse(bundle.classicGeneration);
        const pins = z
          .array(
            z
              .object({
                path: z.string(),
                sha256: z.string(),
                size: z.number().int().nonnegative(),
              })
              .strict(),
          )
          .parse(JSON.parse(evidence.inputPins ?? "null"));
        expect(pins.length).toBeGreaterThan(0);
        for (const pin of pins) {
          const bytes = fs.readFileSync(pin.path);
          expect(bytes.length).toBe(pin.size);
          expect(createHash("sha256").update(bytes).digest("hex")).toBe(pin.sha256);
        }
        const result = await verifyClassicGeneration(
          evidence,
          bundle.content,
          bundle.definition.outputFile,
        );
        expect(result.contentSha256).toBe(bundle.checksum);
        expect(Object.isFrozen(result.generation.inner)).toBe(true);
        expect(result).not.toHaveProperty("acceptedConsumerClosure");
      });
    }
    const first = bundles[0];
    if (!first) throw new Error("actual generation first bundle missing");
    const completed = classicGenerationEvidenceSchema.parse(first.classicGeneration);
    function changeProvenance(
      value: ClassicGenerationEvidence,
      mutate: (p: Record<string, unknown>) => void,
    ) {
      const p = JSON.parse(value.generation.normalizedProvenance) as Record<string, unknown>;
      mutate(p);
      Object.assign(value.generation, { normalizedProvenance: JSON.stringify(p) });
    }
    const setters: Record<string, (value: ClassicGenerationEvidence) => void> = {
      "changed input pins": (v) => Object.assign(v, { inputPins: "[]" }),
      "inner/outer swapped": (v) => Object.assign(v.generation, { inner: v.generation.rollup }),
      "changed source/hash": (v) => Object.assign(v.generation.inner, { code: "changed" }),
      "unknown evidence": (v) => Object.assign(v, { extra: true }),
      header: (v) => Object.assign(v, { header: v.header.replace("generated", "changed") }),
      "physical map": (v) => Object.assign(v, { physicalMap: v.generation.final.map }),
      "content SHA": (v) => Object.assign(v, { contentSha256: "0".repeat(64) }),
    };
    const cases: Array<[string, (value: ClassicGenerationEvidence) => void]> = [
      ...Object.entries(setters),
      ...[
        "runtime-unused-origin.ts",
        "native-build-receipt.ts",
        "bundle-runtime.ts",
        "runtime-bundle-cli.ts",
      ].map<[string, (v: ClassicGenerationEvidence) => void]>((name) => [
        `stale guard source pin ${name}`,
        (value) => {
          const pins = JSON.parse(value.inputPins ?? "null") as Array<{
            path: string;
            sha256: string;
          }>;
          const pin = pins.find((p) => p.path.endsWith(`/${name}`));
          if (!pin) throw new Error("canonical guard source pin missing");
          pin.sha256 = "0".repeat(64);
          Object.assign(value, { inputPins: JSON.stringify(pins) });
        },
      ]),
      [
        "missing normalized maps/rawInputs",
        (value) =>
          Object.assign(value.generation, {
            normalizedProvenance: JSON.stringify({ code: value.generation.normalized.code }),
          }),
      ],
      [
        "changed normalized assembly map",
        (value) =>
          changeProvenance(value, (p) => {
            p.assemblyMap = "{}";
          }),
      ],
      ...["../outside.js", "/outside.js", "different/inventory.js"].map<
        [string, (v: ClassicGenerationEvidence) => void]
      >((name) => [
        name,
        (value) =>
          changeProvenance(value, (p) => {
            const raw = p.rawInputs as Array<{ sourcePath: string }>;
            const first = raw[0];
            if (!first) throw new Error("test first source missing");
            first.sourcePath = name;
          }),
      ]),
      ["omitted completed input pins", (value) => Reflect.deleteProperty(value, "inputPins")],
      [
        "final removed source",
        (value) => {
          const map = JSON.parse(value.generation.final.map) as SourceInventory;
          map.sources.pop();
          map.sourcesContent.pop();
          Object.assign(value.generation.final, { map: JSON.stringify(map) });
        },
      ],
      [
        "inner source content",
        (value) => {
          const map = JSON.parse(value.generation.inner.map) as { sourcesContent: string[] };
          map.sourcesContent = ["other normalized source"];
          Object.assign(value.generation.inner, { map: JSON.stringify(map) });
        },
      ],
      [
        "final added source",
        (value) => {
          const map = JSON.parse(value.generation.final.map) as SourceInventory;
          map.sources.push("extra.js");
          map.sourcesContent.push("var extra=1;");
          Object.assign(value.generation.final, { map: JSON.stringify(map) });
        },
      ],
      [
        "changed literal with coherent hash",
        (value) => {
          const code = "globalThis.eval('other inner');";
          Object.assign(value.generation.final, {
            code,
            sha256: runtimeBundleChecksum(code),
            map: new SourceMapGenerator().toString(),
          });
        },
      ],
    ];
    test.each(cases)("completed evidence rejects %s", async (_name, mutate) => {
      const value = JSON.parse(JSON.stringify(completed)) as ClassicGenerationEvidence;
      mutate(value);
      await expect(
        verifyClassicGeneration(value, first.content, first.definition.outputFile),
      ).rejects.toThrow();
    });
    test.each(["header prefix", "tail", "body"])(
      "completed physical content rejects %s",
      async (kind) => {
        const content =
          kind === "header prefix"
            ? `x${first.content}`
            : kind === "tail"
              ? `${first.content}x`
              : first.content.replace("globalThis.eval", "globalThis.other");
        expect(content).not.toBe(first.content);
        await expect(
          verifyClassicGeneration(completed, content, first.definition.outputFile),
        ).rejects.toThrow();
      },
    );
  }
}
