import { expect, test } from "bun:test";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import {
  fixture,
  fixtureDirectory,
  libraryMap,
} from "./runtime-fragment-loader-fixture-library-map";
export function registerDistinctMalformedUtf8Physical(): void {
  test.each([
    ["BOM", "\ufeffconst retained = 1;"],
    ["Unicode", "/* 日本😀 */ const retained = 1;"],
    ["CRLF", "const retained = 1;\r\nconst next = 2;\r\n"],
  ] as const)("%s provenance retains physical file SHA and canonical bytes", (_name, source) => {
    const { result, sourcePath, definition, sourceLoader } = fixture(source);
    const bytes = fs.readFileSync(path.join(fixtureDirectory, sourcePath));
    expect(Buffer.from(result.code)).toEqual(Buffer.from(sourceLoader.loadDefinition(definition)));
    expect(result.rawInputs[0]?.sourceSha256).toBe(
      createHash("sha256").update(bytes).digest("hex"),
    );
    expect(result.rawInputs[0]?.rawLength).toBe(source.length);
    const original = libraryMap(result.assemblyMap).sourceContentFor(sourcePath);
    expect(original).toBe(source);
  });
  test("distinct malformed UTF8 physical files cannot share a decoded provenance identity", () => {
    const sources = [0xff, 0xfe].map((byte) => {
      const input = fixture("/* valid */");
      const file = path.join(fixtureDirectory, input.sourcePath);
      fs.writeFileSync(file, Buffer.from([0x2f, 0x2a, byte, 0x2a, 0x2f]));
      return { ...input, bytes: fs.readFileSync(file), decoded: fs.readFileSync(file, "utf8") };
    });
    const [first, second] = sources;
    if (!first || !second) throw new Error("malformed UTF8 pair missing");
    expect(first.decoded).toBe(second.decoded);
    expect(createHash("sha256").update(first.bytes).digest("hex")).not.toBe(
      createHash("sha256").update(second.bytes).digest("hex"),
    );
    expect(first.sourceLoader.loadDefinition(first.definition)).toBe(
      second.sourceLoader.loadDefinition(second.definition),
    );
    for (const input of sources)
      expect(() => input.sourceLoader.loadDefinitionWithProvenance(input.definition)).toThrow();
  });
}
