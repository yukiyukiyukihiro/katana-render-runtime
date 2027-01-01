import { expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { collectHtmlFiles, parseSuiteOptions } from "./fidelity-suite";
import { inputFiles } from "./fidelity-suite-collect-html-files";
import { requirementsFile, requirementsInput } from "./requirements-document";
export function registerDiscoversAspectFixturesAlongside(): void {
  test("discovers the assembled requirements document once under the fixture root", () => {
    const html = path.dirname(requirementsInput);
    const parent = path.dirname(html);
    const files = (dir: string) =>
      inputFiles(parseSuiteOptions(["--binary", "probe", "--inputs", dir]));
    const full = requirementsFile();
    const direct = files(html);
    const recursive = files(parent);
    expect(recursive.filter((file) => file === full)).toEqual([full]);
    expect(recursive.filter((file) => file === full || file.startsWith(html + path.sep))).toEqual(
      direct,
    );
    expect(files(path.join(parent, "requirements"))).toEqual([]);
    expect(collectHtmlFiles(parent)).toEqual(recursive);
    expect(
      inputFiles(parseSuiteOptions(["--binary", "probe", "--input", requirementsInput])),
    ).toEqual([full]);
    expect(files(path.join(html, "aspects"))).not.toContain(full);
  });

  test("discovers aspect fixtures alongside the complete document without temporary files", () => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), "krr-aspect-fixtures-"));
    fs.mkdirSync(path.join(directory, "aspects"));
    fs.mkdirSync(path.join(directory, "requirements"));
    fs.writeFileSync(path.join(directory, "requirements", "head.html"), "<p>standalone</p>");
    fs.writeFileSync(path.join(directory, "document.html"), "<p>complete</p>");
    fs.writeFileSync(path.join(directory, "aspects", "tables.html"), "<table></table>");
    fs.writeFileSync(path.join(directory, ".private.html"), "<p>private</p>");
    fs.writeFileSync(path.join(directory, "aspects", "README.md"), "case descriptions");
    try {
      expect(
        collectHtmlFiles(directory)
          .map((file) => path.relative(directory, file))
          .sort(),
      ).toEqual([
        path.join("aspects", "tables.html"),
        "document.html",
        path.join("requirements", "head.html"),
      ]);
    } finally {
      fs.rmSync(directory, { recursive: true, force: true });
    }
  });
}
