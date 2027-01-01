import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const repo = fileURLToPath(new URL("../../", import.meta.url));
const sources = path.join(repo, "tests/fixtures/requirements");
const filename = "anonymized-requirements.html";
export const requirementsInput = path.join(repo, "tests/fixtures/html", filename);
const expected = "75a2a855c10c368b6aa6b5ba8f82259d882e9797cda345acc394ee3405474f61";

const documentOrder = [
  "head.html",
  "layout.css",
  "features.css",
  "status.css",
  "media.css",
  "navigation.html",
  "overview.html",
  "functional-requirements.html",
  "scope.html",
  "design.html",
  "throughput-and-logs.html",
  "input-and-processing.html",
  "availability-and-open-items.html",
  "history.html",
];

const parent = path.join(repo, "tmp", "html-fixtures", expected);
const target = path.join(parent, filename);
const assemblyFiles = new Set([target, ...documentOrder.map((name) => path.join(sources, name))]);

// 構成ファイルと復元済みの一時ファイルは、元の入力パスからだけ採点する。
export function isRequirementsAssemblyFile(file: string): boolean {
  return assemblyFiles.has(file);
}

export function requirementsBytes(): Buffer {
  const parts = documentOrder.map((name) => fs.readFileSync(path.join(sources, name)));
  const document = Buffer.concat(parts);
  if (createHash("sha256").update(document).digest("hex") !== expected)
    throw new Error("Assembled requirements document differs from the original fixture");
  return document;
}

// 比較対象とブラウザーは、改行も含め元の文書と一致する一つのファイルを使う。
export function requirementsFile(): string {
  const document = requirementsBytes();
  fs.mkdirSync(parent, { recursive: true });
  if (!fs.existsSync(target)) {
    const work = fs.mkdtempSync(path.join(parent, ".assembling-"));
    const staged = path.join(work, filename);
    try {
      fs.writeFileSync(staged, document, { flag: "wx" });
      try {
        fs.linkSync(staged, target);
      } catch (error) {
        if (!(error instanceof Error && "code" in error && error.code === "EEXIST")) throw error;
      }
    } finally {
      fs.rmSync(work, { recursive: true, force: true });
    }
  }
  if (!fs.lstatSync(target).isFile() || !fs.readFileSync(target).equals(document))
    throw new Error("Requirements fixture changed during assembly");
  return target;
}
