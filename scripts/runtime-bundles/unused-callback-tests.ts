import { expect, test } from "bun:test";
import { z } from "zod";
import { rendererSources } from "./official-browser-callbacks";
import { inspectOfficialUnusedCallbacks } from "./runtime-unused-contexts";
import { BrowserUnusedOrigin } from "./runtime-unused-origin";
import { browserContext, browserRaw } from "./unused-browser-fixture";
import { diagnosticAt } from "./unused-source-fixture";

export function unusedCallbackTests(): void {
  test.each([
    ["unknown producer", "scripts/mermaid/not-the-producer.ts", (code: string) => code],
    [
      "missing callback",
      rendererSources[1],
      (code: string) => code.replace("page.evaluate", "page.other"),
    ],
    [
      "computed API",
      rendererSources[1],
      (code: string) => code.replace("page.evaluate", 'page["evaluate"]'),
    ],
    [
      "escaped API",
      rendererSources[1],
      (code: string) =>
        code.replace(
          "await page.evaluate(() => (document as FontReadyDocument).fonts.ready);",
          "const escaped = page.evaluate; await escaped(() => (document as FontReadyDocument).fonts.ready);",
        ),
    ],
    [
      "spread callback",
      rendererSources[1],
      (code: string) => code.replace("page.evaluate(() =>", "page.evaluate(...() =>"),
    ],
    [
      "unknown standalone page evaluate",
      rendererSources[1],
      (code: string) =>
        `${code}\nexport function unexpectedPageCall(page: PageHandle) {\n  return page.evaluate(() => document.title);\n}\n`,
    ],
    [
      "callback order drift",
      rendererSources[1],
      (code: string) =>
        code
          .replace("export async function capture(", "export async function __temporaryCapture(")
          .replace("export async function setPrimarySvg(", "export async function capture(")
          .replace(
            "export async function __temporaryCapture(",
            "export async function setPrimarySvg(",
          ),
    ],
  ])("browser callback boundary rejects %s", (label, sourcePath, change) => {
    expect(label.length).toBeGreaterThan(0);
    const rawPath = label === "unknown producer" ? rendererSources[1] : sourcePath;
    const code = browserRaw.get(rawPath)?.code;
    if (!code) throw new Error("missing actual producer");
    expect(() => inspectOfficialUnusedCallbacks(sourcePath, change(code))).toThrow();
  });

  test.each(["sha", "order", "map-source", "tail"])(
    "browser projection rejects changed %s",
    (kind) => {
      const origin = browserContext.origin;
      if (!(origin instanceof BrowserUnusedOrigin)) throw new Error("missing browser origin");
      const raw = new Map(browserRaw);
      const programs = [...origin.programs];
      let code = origin.assembled,
        map = origin.map;
      const first = programs[0];
      if (!first) throw new Error("missing browser provider");
      if (kind === "sha") {
        const source = raw.get(first.sourcePath);
        if (!source) throw new Error("missing browser physical source");
        raw.set(first.sourcePath, { ...source, sha256: "0".repeat(64) });
      }
      if (kind === "order") programs.reverse();
      if (kind === "map-source") {
        const value = z
          .object({ sourcesContent: z.array(z.string()) })
          .passthrough()
          .parse(JSON.parse(map));
        value.sourcesContent[0] = "different physical source";
        map = JSON.stringify(value);
      }
      if (kind === "tail") code += "unknownCallback();";
      expect(() => new BrowserUnusedOrigin(code, map, programs, raw)).toThrow();
    },
  );

  test("browser diagnostic spanning erased type cannot borrow an adjacent raw mapping", () => {
    const code = browserContext.origin.assembled;
    const marker = "__katanaOfficialReference";
    const end = code.lastIndexOf(marker) + marker.length;
    const start = code.lastIndexOf("window", end);
    expect(() =>
      browserContext.origin.resolve(diagnosticAt(code, start, end - start), "assembled"),
    ).toThrow("discontinuous");
  });
}
