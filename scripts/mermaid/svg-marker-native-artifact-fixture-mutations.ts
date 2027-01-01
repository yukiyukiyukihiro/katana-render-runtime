import fs from "node:fs";
import path from "node:path";
import {
  type ArtifactMutation,
  artifactDirectory,
  duplicateInput,
  symlinkArtifactDirectory,
  symlinkArtifactFile,
  symlinkArtifactRoot,
  updateFirstMetadata,
} from "./svg-marker-native-artifact-fixture-update-first-metadata";
export const artifactMutations: readonly ArtifactMutation[] = [
  [
    "missing artifact",
    (fixture) => {
      fs.rmSync(artifactDirectory(fixture, 0), { recursive: true });
      return fixture.artifactRoot;
    },
    "native failure artifact directory set is incomplete or contains extras",
  ],
  [
    "extra artifact",
    (fixture) => {
      fs.mkdirSync(path.join(fixture.artifactRoot, "svg-render-failure-extra"));
      return fixture.artifactRoot;
    },
    "native failure artifact directory set is incomplete or contains extras",
  ],
  [
    "extra artifact file",
    (fixture) => {
      fs.writeFileSync(path.join(artifactDirectory(fixture, 0), "extra.txt"), "extra");
      return fixture.artifactRoot;
    },
    "native failure artifact contents are incomplete or contain extras",
  ],
  ["duplicate input", duplicateInput, "native failure artifact input is unknown or duplicated"],
  [
    "unsafe metadata path",
    (fixture) =>
      updateFirstMetadata(fixture, (metadata) => {
        metadata.input = "\0outside.svg";
      }),
    "native failure artifact input path is unsafe",
  ],
  [
    "wrong reference",
    (fixture) =>
      updateFirstMetadata(fixture, (metadata) => {
        const otherCase = fixture.inventory.cases[1];
        if (!otherCase) throw new Error("artifact inventory fixture is incomplete");
        const otherReference = path.join(
          fixture.fixtureRoot,
          otherCase.input.replace(/\.svg$/u, ".png"),
        );
        metadata.reference = path.relative(fixture.crateRoot, otherReference);
      }),
    "native failure artifact metadata differs from its inventory case",
  ],
  [
    "wrong dimensions",
    (fixture) =>
      updateFirstMetadata(fixture, (metadata) => {
        metadata.height = 149;
      }),
    "native failure artifact metadata differs from its inventory case",
  ],
  [
    "unknown metadata field",
    (fixture) =>
      updateFirstMetadata(fixture, (metadata) => {
        metadata.binarySha256 = "f".repeat(64);
      }),
    "native failure artifact metadata is invalid",
  ],
  [
    "symlink artifact root",
    symlinkArtifactRoot,
    "native failure artifact directory is missing, unsafe, or not canonical",
  ],
  [
    "symlink artifact directory",
    symlinkArtifactDirectory,
    "native failure artifact directory is missing, unsafe, or not canonical",
  ],
  [
    "symlink artifact file",
    symlinkArtifactFile,
    "native failure artifact file is missing, unsafe, or not canonical",
  ],
];
