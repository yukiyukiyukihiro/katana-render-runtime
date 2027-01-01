import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { markerInventoryFixture } from "./svg-marker-inventory-test-fixture";

interface Fixture {
  root: string;
  repoRoot: string;
  crateRoot: string;
  fixtureRoot: string;
  artifactRoot: string;
  inventory: ReturnType<typeof markerInventoryFixture>;
  artifactDirectories: string[];
}
export function withFixture(run: (fixture: Fixture) => void): void {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "krr-native-svg-artifact-")));
  try {
    const repoRoot = path.join(root, "repo");
    const crateRoot = path.join(repoRoot, "crates/katana-render-runtime");
    const fixtureRoot = path.join(repoRoot, "tests/fixtures/svg-engine/upstream/resvg/tests");
    const artifactRoot = path.join(root, "artifacts");
    fs.mkdirSync(crateRoot, { recursive: true });
    fs.mkdirSync(artifactRoot, { recursive: true });
    const inventory = markerInventoryFixture();
    const artifactDirectories = inventory.cases.map((entry, index) => {
      const input = path.join(fixtureRoot, entry.input);
      const reference = path.join(fixtureRoot, entry.input.replace(/\.svg$/u, ".png"));
      fs.mkdirSync(path.dirname(input), { recursive: true });
      fs.writeFileSync(input, "fixture svg");
      fs.writeFileSync(reference, "fixture reference png");
      const directory = path.join(
        artifactRoot,
        `svg-render-failure-${String(index).padStart(4, "0")}`,
      );
      fs.mkdirSync(directory);
      fs.writeFileSync(path.join(directory, "actual.png"), "unread placeholder png");
      fs.writeFileSync(
        path.join(directory, "metadata.json"),
        JSON.stringify({
          input: path.relative(crateRoot, input),
          reference: path.relative(crateRoot, reference),
          width: entry.requestedWidth,
          height: entry.requestedHeight,
          differentPixels: 1,
        }),
      );
      return directory;
    });
    run({
      root,
      repoRoot,
      crateRoot,
      fixtureRoot,
      artifactRoot,
      inventory,
      artifactDirectories,
    });
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}
export function artifactDirectory(fixture: Fixture, index: number): string {
  const directory = fixture.artifactDirectories[index];
  if (!directory) throw new Error("artifact fixture is incomplete");
  return directory;
}
export function updateFirstMetadata(
  fixture: Fixture,
  update: (metadata: Record<string, unknown>) => void,
): string {
  const metadataPath = path.join(artifactDirectory(fixture, 0), "metadata.json");
  const metadata = JSON.parse(fs.readFileSync(metadataPath, "utf8")) as Record<string, unknown>;
  update(metadata);
  fs.writeFileSync(metadataPath, JSON.stringify(metadata));
  return fixture.artifactRoot;
}
export function duplicateInput(fixture: Fixture): string {
  const firstMetadata = path.join(artifactDirectory(fixture, 0), "metadata.json");
  const secondMetadata = path.join(artifactDirectory(fixture, 1), "metadata.json");
  fs.writeFileSync(secondMetadata, fs.readFileSync(firstMetadata));
  return fixture.artifactRoot;
}
export function symlinkArtifactRoot(fixture: Fixture): string {
  const alias = path.join(fixture.root, "artifact-root-alias");
  fs.symlinkSync(fixture.artifactRoot, alias, "dir");
  return alias;
}
export function symlinkArtifactDirectory(fixture: Fixture): string {
  const directory = artifactDirectory(fixture, 0);
  const moved = path.join(fixture.root, "saved-artifact-directory");
  fs.renameSync(directory, moved);
  fs.symlinkSync(moved, directory, "dir");
  return fixture.artifactRoot;
}
export function symlinkArtifactFile(fixture: Fixture): string {
  const pngPath = path.join(artifactDirectory(fixture, 0), "actual.png");
  const target = path.join(fixture.root, "saved-actual.png");
  fs.renameSync(pngPath, target);
  fs.symlinkSync(target, pngPath);
  return fixture.artifactRoot;
}
export type ArtifactMutation = readonly [
  label: string,
  root: (fixture: Fixture) => string,
  expectedError: string,
];
