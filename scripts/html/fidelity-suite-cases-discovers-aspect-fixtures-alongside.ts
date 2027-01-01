import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { collectHtmlFiles } from "./fidelity-suite";
export function registerDiscoversAspectFixturesAlongside(): void {
  test("discovers aspect fixtures alongside the complete document without temporary files", () => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), "krr-aspect-fixtures-"));
    fs.mkdirSync(path.join(directory, "aspects"));
    fs.writeFileSync(path.join(directory, "document.html"), "<p>complete</p>");
    fs.writeFileSync(path.join(directory, "aspects", "tables.html"), "<table></table>");
    fs.writeFileSync(path.join(directory, ".private.html"), "<p>private</p>");
    fs.writeFileSync(path.join(directory, "aspects", "README.md"), "case descriptions");
    try {
      expect(
        collectHtmlFiles(directory)
          .map((file) => path.relative(directory, file))
          .sort(),
      ).toEqual([path.join("aspects", "tables.html"), "document.html"]);
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
}
