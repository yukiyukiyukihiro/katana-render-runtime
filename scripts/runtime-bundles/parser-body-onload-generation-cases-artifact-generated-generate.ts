import { beforeAll } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { generateParserBodyOnload } from "./parser-body-onload-generation";
import { artifact, directory, root } from "./parser-body-onload-generation-fixture-options";
export function registerArtifactGeneratedGenerate(): void {
  beforeAll(() => {
    artifact.generated = generateParserBodyOnload(
      fs.readFileSync(path.join(directory, "parser_body_onload.ts"), "utf8"),
      root,
    );
  });
}
