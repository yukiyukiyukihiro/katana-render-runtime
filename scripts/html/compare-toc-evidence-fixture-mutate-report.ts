import fs from "node:fs";
import path from "node:path";
import type { JsonObject } from "./compare-toc-evidence-fixture-destinations";
import { sha256File } from "./reference-capture";
export function mutateReport(
  root: string,
  width: number,
  mutate: (value: JsonObject) => void,
): void {
  const file = path.join(root, `krr-${width}`, "toc-report.json");
  const value = JSON.parse(fs.readFileSync(file, "utf8")) as JsonObject;
  mutate(value);
  fs.writeFileSync(file, JSON.stringify(value));
  const manifestPath = path.join(root, "manifest.json");
  const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8")) as JsonObject;
  const cases = manifest.cases as JsonObject[];
  const entry = cases.find((item) => item.report === file);
  if (entry === undefined) throw new Error("fixture manifest entry missing");
  entry.report_sha256 = sha256File(file);
  fs.writeFileSync(manifestPath, JSON.stringify(manifest));
}
export function firstEntry(value: JsonObject): JsonObject {
  const entry = (value.entries as JsonObject[]).at(0);
  if (entry === undefined) throw new Error("fixture entry missing");
  return entry;
}
