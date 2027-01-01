import { expect, test } from "bun:test";
import { runInContext } from "node:vm";
import { probe, runtimeContext } from "./dom-css-font-variables-contract-fixture-independent-cases";
export function registerMermaidRenderingInheritsFamilies(): void {
  test("font variables compute at their declaration element before inheritance", () => {
    const actual = probe<string[]>(`
    const parent = document.createElement("div");
    parent.style.cssText = "--base: Noto Sans; --family: var(--base); font-family: var(--family)";
    document.body.appendChild(parent);
    const child = document.createElement("span");
    child.style.cssText = "--base: sans-serif; font-family: var(--family)";
    parent.appendChild(child);
    const own = document.createElement("span");
    own.style.cssText = "--base: sans-serif; --family: var(--base); font-family: var(--family)";
    parent.appendChild(own);
    return [getComputedStyle(parent).fontFamily, getComputedStyle(child).fontFamily,
      getComputedStyle(own).fontFamily, getComputedStyle(child).getPropertyValue("font-family")];
  `);
    expect(actual).toEqual(["Noto Sans", "Noto Sans", "sans-serif", "Noto Sans"]);
  });
  test("setProperty rejects invalid font-family values without changing the declaration", () => {
    const actual = probe<{ value: string; priority: string; computed: string }>(`
    const node = document.createElement("span");
    node.style.setProperty("font-family", '"trebuchet ms", verdana, arial, sans-serif', "important");
    node.style.setProperty("font-family", '"trebuchet ms", verdana, arial, sans-serif;');
    return { value: node.style.getPropertyValue("font-family"),
      priority: node.style.getPropertyPriority("font-family"), computed: getComputedStyle(node).fontFamily };
  `);
    expect(actual).toEqual({
      value: '"trebuchet ms", verdana, arial, sans-serif',
      priority: "important",
      computed: '"trebuchet ms", verdana, arial, sans-serif',
    });
  });
  test("Mermaid rendering inherits font families from the raw producer body environment", async () => {
    const context = runtimeContext();
    runInContext(
      `
      const bodyFont = document.createElement("span");
      document.body.appendChild(bodyFont);
      const invalid = document.createElement("span");
      invalid.style.setProperty("font-family", '"trebuchet ms", verdana, arial, sans-serif;');
      document.body.appendChild(invalid);
      const empty = document.createElement("span");
      document.body.appendChild(empty);
      const inherited = document.createElement("span");
      inherited.style.fontFamily = "inherit";
      document.body.appendChild(inherited);
      const unset = document.createElement("span");
      unset.style.fontFamily = "unset";
      document.body.appendChild(unset);
      const explicit = document.createElement("span");
      explicit.style.fontFamily = '"trebuchet ms", verdana, arial, sans-serif';
      document.body.appendChild(explicit);
      const initial = document.createElement("span");
      initial.style.fontFamily = "initial";
      document.body.appendChild(initial);
      globalThis.__fontFamiliesAtInitialize = null;
      globalThis.mermaid = {
        initialize() {
          globalThis.__fontFamiliesAtInitialize = [bodyFont, invalid, empty, inherited, unset, explicit, initial]
            .map((node) => getComputedStyle(node).fontFamily);
        },
        async render() {
          throw new Error("stop after observing host fonts");
        },
      };
    `,
      context,
    );

    let renderError = "";
    try {
      await (runInContext(
        `katanaRunMermaidRuntime({
        source: "graph TD; A-->B", diagramType: "flowchart", svgId: "font-inheritance",
        theme: "dark", background: "#000", fill: "#111", text: "#fff",
        stroke: "#fff", arrow: "#fff",
      })`,
        context,
      ) as Promise<unknown>);
    } catch (error) {
      renderError = String(error);
    }

    expect(renderError).toContain("stop after observing host fonts");
    const actual = JSON.parse(
      runInContext("JSON.stringify(globalThis.__fontFamiliesAtInitialize)", context) as string,
    ) as string[];
    const bodyFamily = '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
    expect(actual).toEqual([
      bodyFamily,
      bodyFamily,
      bodyFamily,
      bodyFamily,
      bodyFamily,
      '"trebuchet ms", verdana, arial, sans-serif',
      "trebuchet ms, verdana, arial, sans-serif",
    ]);
  });
  test("setProperty accepts quoted, generic, CSS-wide, variable and escaped font families", () => {
    const actual = probe<string[]>(`
    const quoted = document.createElement("span");
    quoted.style.setProperty("font-family", '"A;B", sans-serif');
    const generic = document.createElement("span");
    generic.style.setProperty("font-family", "sans-serif");
    const cssWide = document.createElement("span");
    cssWide.style.setProperty("font-family", "inherit");
    const variable = document.createElement("span");
    variable.style.setProperty("--Family", "Noto Sans");
    variable.style.setProperty("font-family", "var(--Family, serif)");
    const escaped = document.createElement("span");
    escaped.style.setProperty("font-family", "Noto\\ Sans");
    return [quoted, generic, cssWide, variable, escaped].map((node) => node.style.getPropertyValue("font-family"));
  `);
    expect(actual).toEqual([
      '"A;B", sans-serif',
      "sans-serif",
      "inherit",
      "var(--Family, serif)",
      "Noto Sans",
    ]);
  });
  test("setProperty rejects malformed font variables without erasing the last valid value", () => {
    const actual = probe<{ value: string; priority: string }>(`
    const node = document.createElement("span");
    node.style.setProperty("font-family", "Noto Sans", "important");
    node.style.setProperty("font-family", "var(not-custom, serif)");
    return { value: node.style.getPropertyValue("font-family"), priority: node.style.getPropertyPriority("font-family") };
  `);
    expect(actual).toEqual({ value: "Noto Sans", priority: "important" });
  });
}
