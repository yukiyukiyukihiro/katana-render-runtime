import { expect, test } from "bun:test";
import { checkParserBodyOnload } from "./parser-body-onload-generation";
import { artifact, original } from "./parser-body-onload-generation-fixture-options";
export function registerExactByteWhitespaceComments(): void {
  test("exact-byte check rejects whitespace, comments and changed execution", () => {
    for (const changed of [
      `${original}\n`,
      `// extra\n${original}`,
      original.replace('"load"', '"other"'),
    ]) {
      expect(() => checkParserBodyOnload(artifact.generated, changed)).toThrow("runtime is stale");
    }
  });
}
