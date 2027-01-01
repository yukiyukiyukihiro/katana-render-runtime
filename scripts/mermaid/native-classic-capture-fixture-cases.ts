import fs from "node:fs";
import path from "node:path";
import { fieldCases } from "./native-classic-capture-fixture-field-cases";
import {
  type CaptureFixture,
  program,
  replaceRequest,
  writeFile,
} from "./native-classic-capture-test-fixture";
export const cases: Array<[string, (f: CaptureFixture) => void, boolean?]> = [
  ...fieldCases({ extra: true }, (f) => f.envelope),
  ...fieldCases({ extra: true }),
  ...fieldCases({ extra: true }, (f) => f.envelope.capture.request),
  ...fieldCases({ extra: true }, (f) => program(f, 0)),
  ...fieldCases({
    schema: "unknown",
    status: "started",
    eventTarget: "other",
    scriptKind: "module",
    requiresExternalExitEvidence: false,
    acceptedConsumerClosure: true,
  }),
  [
    "missing program",
    (f) => {
      f.envelope.capture.programs.pop();
    },
  ],
  [
    "duplicate program",
    (f) => {
      f.envelope.capture.programs[1] = program(f, 0);
    },
  ],
  [
    "extra program",
    (f) => {
      f.envelope.capture.programs.push(program(f, 0));
    },
  ],
  ...fieldCases({ name: "mermaid.min.js", index: 1, completed: false }, (f) => program(f, 0)),
  ...fieldCases({ sha256: "0".repeat(64), size: -1 }, (f) => program(f, 0).file),
  [
    "wrong size",
    (f) => {
      program(f, 0).file.size += 1;
    },
  ],
  [
    "manifest hash",
    (f) => {
      f.envelope.manifest.sha256 = "0".repeat(64);
    },
    false,
  ],
  [
    "embedded/manifest mismatch",
    (f) => {
      f.envelope.capture.status = "started";
    },
    false,
  ],
  [
    "valid embedded/manifest mismatch",
    (f) => {
      program(f, 0).file.sha256 = "0".repeat(64);
    },
    false,
  ],
  [
    "manifest missing",
    (f) => {
      fs.renameSync(f.envelope.manifest.path, path.join(f.root, "moved"));
    },
    false,
  ],
  [
    "request missing field",
    (f) => {
      delete f.request.arrow;
      replaceRequest(f);
    },
  ],
  [
    "request extra field",
    (f) => {
      f.request.extra = "x";
      replaceRequest(f);
    },
  ],
  [
    "request non-string field",
    (f) => {
      f.request.theme = 4;
      replaceRequest(f);
    },
  ],
  [
    "request source mismatch",
    (f) => {
      f.request.source = "other";
      replaceRequest(f);
    },
  ],
  [
    "Zen request normal tuple",
    (f) => {
      f.request.diagramType = "zenuml";
      replaceRequest(f);
    },
  ],
  ...["reserialized", "other callee", "extra statement"].map<[string, (f: CaptureFixture) => void]>(
    (kind) => [
      kind,
      (f) => {
        const last = program(f, 3);
        const pretty = JSON.stringify(f.request, null, 2);
        const bytes =
          kind === "reserialized"
            ? `katanaRunMermaidRuntime(${JSON.stringify(f.request)});`
            : kind === "other callee"
              ? `other(${pretty});`
              : `katanaRunMermaidRuntime(${pretty});void 0;`;
        last.file = writeFile(last.file.path, bytes);
      },
    ],
  ),
  [
    "invalid UTF8 script",
    (f) => {
      const first = program(f, 0);
      first.file = writeFile(first.file.path, Buffer.from([0xff]));
    },
  ],
  [
    "invalid UTF8 request",
    (f) => {
      f.envelope.capture.request = writeFile(f.envelope.capture.request.path, Buffer.from([0xff]));
    },
  ],
  [
    "request BOM",
    (f) => {
      f.envelope.capture.request = writeFile(
        f.envelope.capture.request.path,
        `\ufeff${JSON.stringify(f.request)}`,
      );
    },
  ],
  [
    "path alias",
    (f) => {
      program(f, 1).file = program(f, 0).file;
    },
  ],
  [
    "traversal path",
    (f) => {
      program(f, 0).file.path =
        `${f.artifactDir}/../${path.basename(f.artifactDir)}/classic-script-00.js`;
    },
  ],
  [
    "different attempt",
    (f) => {
      program(f, 0).file = writeFile(path.join(f.root, "classic-script-00.js"), "var unit0 = 0;");
    },
  ],
  [
    "file symlink",
    (f) => {
      const first = program(f, 0);
      const moved = path.join(f.root, "moved");
      fs.renameSync(first.file.path, moved);
      fs.symlinkSync(moved, first.file.path);
    },
  ],
  [
    "hardlink role",
    (f) => {
      const first = program(f, 0);
      const second = program(f, 1);
      fs.renameSync(second.file.path, path.join(f.root, "moved"));
      fs.linkSync(first.file.path, second.file.path);
      second.file = { ...first.file, path: second.file.path };
    },
  ],
];
