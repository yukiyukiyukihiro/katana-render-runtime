import { expect, test } from "bun:test";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { parseJsonValue, sha256 } from "./mermaid-pair-manifest";
import { digestFileRecords } from "./native-build-receipt";
import {
  captureLiveSourceObservation,
  parseLiveSourceObservation,
  verifyLiveSourceObservation,
} from "./native-live-source-observation";
import {
  captureNativeCoverageSourceInputs,
  captureNativeSourceManifest,
} from "./native-source-manifest";
import {
  commitFiles,
  git,
  runNativeSourceManifestCli,
  withGitRepository,
} from "./native-source-manifest-fixture-git-repository";
export function registerCoverageDigestIgnoresQuality(): void {
  test("coverage source digest ignores only the quality task ledger bytes", () => {
    withGitRepository((root) => {
      fs.mkdirSync(path.join(root, "docs"));
      fs.writeFileSync(path.join(root, "docs/quality-gate-improvement-tasks.md"), "ledger one");
      fs.writeFileSync(path.join(root, "docs/other.md"), "other docs one");
      fs.writeFileSync(path.join(root, "source.rs"), "source one");
      commitFiles(root, ["docs/quality-gate-improvement-tasks.md", "docs/other.md", "source.rs"]);

      const initialManifest = captureNativeSourceManifest(root);
      const initialCoverage = captureNativeCoverageSourceInputs(root);
      expect(initialCoverage).toEqual({
        schema: "krr-native-coverage-source-inputs-v1",
        sourceDigest: initialManifest.digest,
        coverageInputDigest: digestFileRecords(
          initialManifest.files.filter(
            (file) => file.path !== path.join(root, "docs/quality-gate-improvement-tasks.md"),
          ),
        ),
      });

      const mutations = [
        {
          path: "docs/quality-gate-improvement-tasks.md",
          content: "ledger two",
          fullDigestChanges: true,
          coverageDigestChanges: false,
        },
        {
          path: "source.rs",
          content: "source two",
          fullDigestChanges: true,
          coverageDigestChanges: true,
        },
        {
          path: "docs/other.md",
          content: "other docs two",
          fullDigestChanges: true,
          coverageDigestChanges: true,
        },
      ];
      let previous = initialCoverage;
      for (const mutation of mutations) {
        fs.writeFileSync(path.join(root, mutation.path), mutation.content);
        const manifest = captureNativeSourceManifest(root);
        const coverage = captureNativeCoverageSourceInputs(root);
        expect(manifest.digest !== previous.sourceDigest).toBe(mutation.fullDigestChanges);
        expect(coverage.coverageInputDigest !== previous.coverageInputDigest).toBe(
          mutation.coverageDigestChanges,
        );
        previous = coverage;
      }

      git(root, ["rm", "--cached", "--", "docs/quality-gate-improvement-tasks.md"]);
      fs.unlinkSync(path.join(root, "docs/quality-gate-improvement-tasks.md"));
      expect(() => captureNativeCoverageSourceInputs(root)).toThrow(
        "Native coverage source inputs require exactly one quality task ledger",
      );
    });
  });
  test("CLI requires --root and prints one captured JSON manifest", () => {
    withGitRepository((root) => {
      fs.mkdirSync(path.join(root, "docs"));
      fs.writeFileSync(path.join(root, "docs/quality-gate-improvement-tasks.md"), "ledger");
      fs.writeFileSync(path.join(root, "source.rs"), "source");
      commitFiles(root, ["docs/quality-gate-improvement-tasks.md", "source.rs"]);
      const success = runNativeSourceManifestCli(["--root", root]);
      expect(success.exitCode).toBe(0);
      expect(success.stderr.toString("utf8")).toBe("");
      expect(JSON.parse(success.stdout.toString("utf8"))).toEqual(
        captureNativeSourceManifest(root),
      );

      const coverageInputs = runNativeSourceManifestCli(["--root", root, "--coverage-inputs"]);
      expect(coverageInputs.exitCode).toBe(0);
      expect(coverageInputs.stderr.toString("utf8")).toBe("");
      expect(JSON.parse(coverageInputs.stdout.toString("utf8"))).toEqual(
        captureNativeCoverageSourceInputs(root),
      );

      const missingRoot = runNativeSourceManifestCli([]);
      expect(missingRoot.exitCode).toBe(1);
      expect(missingRoot.stdout.toString("utf8")).toBe("");

      const unknownArgument = runNativeSourceManifestCli(["--root", root, "--extra"]);
      expect(unknownArgument.exitCode).toBe(1);
      expect(unknownArgument.stdout.toString("utf8")).toBe("");
    });
  });
  test("records and independently parses clean, dirty, untracked and staged live source", () => {
    withGitRepository((root) => {
      fs.writeFileSync(path.join(root, "source.rs"), "committed\n");
      commitFiles(root, ["source.rs"]);
      const clean = captureLiveSourceObservation(root);
      expect(clean.statusBase64).toBe("");
      expect(clean.head).toBe(git(root, ["rev-parse", "HEAD"]).trim());
      expect(clean.manifest.files[0]?.sha256).toBe(sha256(Buffer.from("committed\n")));
      const json = (input: object) => parseJsonValue(JSON.stringify(input), "observation");
      expect(verifyLiveSourceObservation(root, json(clean))).toEqual(clean);

      fs.writeFileSync(path.join(root, "source.rs"), "modified\n");
      fs.writeFileSync(path.join(root, "extra.rs"), "untracked\n");
      const dirty = captureLiveSourceObservation(root);
      expect(dirty.head).toBe(clean.head);
      expect(dirty.indexSha256).toBe(clean.indexSha256);
      expect(dirty.statusBase64).toBe(
        execFileSync("git", ["status", "--porcelain=v1", "-z", "--untracked-files=all"], {
          cwd: root,
          env: { ...process.env, GIT_OPTIONAL_LOCKS: "0" },
        }).toString("base64"),
      );
      expect(dirty.manifest.files.map((file) => path.basename(file.path))).toEqual([
        "extra.rs",
        "source.rs",
      ]);
      expect(dirty.manifest.files[1]?.sha256).toBe(sha256(Buffer.from("modified\n")));
      expect(verifyLiveSourceObservation(root, json(dirty))).toEqual(dirty);
      expect(parseLiveSourceObservation(json(clean))).toEqual(clean);
      expect(() => verifyLiveSourceObservation(root, json(clean))).toThrow();

      git(root, ["add", "source.rs"]);
      const staged = captureLiveSourceObservation(root);
      expect(staged.indexSha256).not.toBe(dirty.indexSha256);
      expect(staged.indexSha256).toBe(sha256(fs.readFileSync(path.join(root, ".git", "index"))));
      expect(staged.manifest).toEqual(dirty.manifest);
      expect(() => verifyLiveSourceObservation(root, json(dirty))).toThrow();
    });
  });
}
