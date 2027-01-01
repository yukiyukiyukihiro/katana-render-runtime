import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { parseJsonValue } from "./mermaid-pair-manifest";
import {
  captureLiveSourceObservation,
  parseLiveSourceObservation,
  verifyLiveSourceObservation,
} from "./native-live-source-observation";
import { commitFiles, withGitRepository } from "./native-source-manifest-fixture-git-repository";
export function registerNoncanonicalRootsMalformedLive(): void {
  test("rejects noncanonical roots and malformed live observations", () => {
    withGitRepository((root) => {
      fs.writeFileSync(path.join(root, "source.rs"), "source\n");
      commitFiles(root, ["source.rs"]);
      const observed = captureLiveSourceObservation(root);
      const json = (input: object) => parseJsonValue(JSON.stringify(input), "observation");
      const symlink = path.join(root, "alias");
      fs.symlinkSync(root, symlink);
      for (const noncanonical of [".", `${root}/.`, `${root}/missing/..`, symlink]) {
        expect(() => captureLiveSourceObservation(noncanonical)).toThrow();
        expect(() => verifyLiveSourceObservation(noncanonical, json(observed))).toThrow();
      }
      fs.unlinkSync(symlink);
      const mutations = [
        { ...observed, head: "0".repeat(40) },
        { ...observed, indexSha256: "0".repeat(64) },
        { ...observed, statusBase64: "AA==" },
        { ...observed, manifest: { ...observed.manifest, digest: "0".repeat(64) } },
        { ...observed, accepted: true },
      ];
      for (const mutation of mutations) {
        expect(() => verifyLiveSourceObservation(root, json(mutation))).toThrow();
      }
      expect(() => parseLiveSourceObservation(json(mutations[3] ?? {}))).toThrow();
      expect(() => parseLiveSourceObservation(json(mutations[4] ?? {}))).toThrow();
    });
  });
}
