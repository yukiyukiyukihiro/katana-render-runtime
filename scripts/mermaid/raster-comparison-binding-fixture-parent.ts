import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { rasterSha256 } from "./raster-production-binding";

// この合成fixtureは外部信頼境界の拒否検査専用で、実producerの観測証拠には使わない。
const configuredFixtureRoot = process.env.MERMAID_RASTER_BINDING_TEST_ROOT;
const allowedFixtureParents = [fs.realpathSync(os.tmpdir()), fs.realpathSync(path.resolve("tmp"))];
function fixtureParent() {
  let fixtureParent = fs.realpathSync(os.tmpdir());
  if (configuredFixtureRoot !== undefined) {
    if (!path.isAbsolute(configuredFixtureRoot)) {
      throw new Error(
        "MERMAID_RASTER_BINDING_TEST_ROOT must be an absolute existing TMP directory",
      );
    }
    fixtureParent = fs.realpathSync(configuredFixtureRoot);
    const isScoped = allowedFixtureParents.some((allowed) => {
      const relative = path.relative(allowed, fixtureParent);
      return (
        relative === "" ||
        (!relative.startsWith(`..${path.sep}`) && relative !== ".." && !path.isAbsolute(relative))
      );
    });
    if (!isScoped) {
      throw new Error(
        "MERMAID_RASTER_BINDING_TEST_ROOT must remain under an approved TMP directory",
      );
    }
  }
  return fixtureParent;
}
export const fixtureRoot = fs.mkdtempSync(
  path.join(fixtureParent(), "katana-mermaid-raster-binding-test-"),
);
export const hash = (text: string) => rasterSha256(Buffer.from(text));
export const svg = Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>');
export const png = Buffer.from("unit PNG bytes: not a real browser capture");
