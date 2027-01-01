import { expect, test } from "bun:test";
import { readFileSync, writeFileSync } from "node:fs";
import { sha256, verifiedThirdPartyJavascript } from "./duplication-check";
import { assetBytes, withManifestFixture } from "./duplication-check-fixture-manifest";
import { manifestRelativePath, resourcesRoot } from "./duplication-check-fixture-source-state";
export function registerUnknownManifestFieldsEscaping(): void {
  test("rejects unknown manifest fields, escaping paths and duplicate identities", () => {
    withManifestFixture(({ repo, asset, helper, manifest }) => {
      const original = JSON.parse(readFileSync(manifest, "utf8")) as {
        resources: Array<{
          logicalPath: string;
          sourceKind: string;
          byteSize: number;
          sha256: string;
        }>;
      };
      const entry = original.resources[0];
      if (!entry) throw new Error("fixture manifest entry is missing");
      const verify = () =>
        verifiedThirdPartyJavascript(repo, [asset, helper], manifestRelativePath, resourcesRoot, [
          "drawio-shapes",
          "drawio-webapp",
        ]);
      for (const resources of [
        [{ ...entry, logicalPath: "../outside.js" }],
        [{ ...entry, byteSize: -1 }],
        [{ ...entry, sha256: "unverified" }],
        [{ ...entry, approved: true }],
        [entry, entry],
      ]) {
        writeFileSync(manifest, JSON.stringify({ ...original, resources }));
        expect(verify).toThrow();
      }
      writeFileSync(manifest, JSON.stringify({ ...original, skipVerification: true }));
      expect(verify).toThrow("Unrecognized key");
    });
  });
  test("accepts the upstream images resource namespace without excluding owned JavaScript", () => {
    withManifestFixture(({ repo, asset, helper, manifest }) => {
      const original = JSON.parse(readFileSync(manifest, "utf8")) as {
        resources: Array<{
          logicalPath: string;
          sourceKind: string;
          byteSize: number;
          sha256: string;
        }>;
      };
      original.resources.push({
        logicalPath: "images/logo.png",
        sourceKind: "drawio-webapp",
        byteSize: 1,
        sha256: sha256("x"),
      });
      writeFileSync(manifest, JSON.stringify(original));
      const excluded = verifiedThirdPartyJavascript(
        repo,
        [asset, helper],
        manifestRelativePath,
        resourcesRoot,
        ["drawio-shapes", "drawio-webapp"],
      );
      expect(excluded.has(asset)).toBe(true);
      expect(excluded.has(helper)).toBe(false);
    });
  });
  test("excludes only hash-pinned third-party JavaScript and keeps owned helpers", () => {
    withManifestFixture(({ repo, asset, helper }) => {
      const excluded = verifiedThirdPartyJavascript(
        repo,
        [asset, helper],
        manifestRelativePath,
        resourcesRoot,
        ["drawio-shapes", "drawio-webapp"],
      );
      expect(excluded.get(asset)).toBe(sha256(assetBytes));
      expect(excluded.has(helper)).toBe(false);
    });
  });
  test("rejects a third-party asset whose physical hash or size differs from the manifest", () => {
    withManifestFixture(({ repo, asset, helper }) => {
      writeFileSync(asset, "changed asset");
      expect(() =>
        verifiedThirdPartyJavascript(repo, [asset, helper], manifestRelativePath, resourcesRoot, [
          "drawio-shapes",
          "drawio-webapp",
        ]),
      ).toThrow("hash/size mismatch");
    });
  });
  test("rejects unknown source kinds and does not omit an unlisted owned JavaScript file", () => {
    withManifestFixture(({ repo, asset, helper, manifest }) => {
      const content = JSON.parse(readFileSync(manifest, "utf8")) as {
        resources: Array<Record<string, unknown>>;
      };
      const entry = content.resources[0];
      if (entry === undefined) throw new Error("fixture manifest entry is missing");
      entry.sourceKind = "unknown-origin";
      writeFileSync(manifest, JSON.stringify(content));
      expect(() =>
        verifiedThirdPartyJavascript(repo, [asset, helper], manifestRelativePath, resourcesRoot, [
          "drawio-shapes",
          "drawio-webapp",
        ]),
      ).toThrow("unknown sourceKind");
      entry.sourceKind = "drawio-shapes";
      writeFileSync(manifest, JSON.stringify(content));
      const excluded = verifiedThirdPartyJavascript(
        repo,
        [asset, helper],
        manifestRelativePath,
        resourcesRoot,
        ["drawio-shapes", "drawio-webapp"],
      );
      expect(excluded.has(helper)).toBe(false);
    });
  });
}
