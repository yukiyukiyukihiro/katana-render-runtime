import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import path from "node:path";
import { runInContext } from "node:vm";
import {
  definition,
  probe,
  root,
  runtimeContext,
} from "./dom-css-font-variables-contract-fixture-independent-cases";
export function registerAcyclicSelfCycleBack(): void {
  test("font resolver is evaluated from the current canonical raw assembler", () => {
    const cssPath =
      "crates/katana-render-runtime/src/markdown/mermaid_renderer/js_runtime/dom_css_style_variables.js";
    expect(definition.fragments.filter((fragment) => fragment.sourcePath === cssPath)).toHaveLength(
      1,
    );
    const source = readFileSync(path.join(root, cssPath), "utf8");
    const match = source.match(/function katanaResolvedCssVariableValue\([\s\S]*?\n}/);
    if (!match) throw new Error("Current raw CSS variable resolver is missing");
    const evaluated: unknown = runInContext(
      "katanaResolvedCssVariableValue.toString()",
      runtimeContext(),
    );
    expect(evaluated).toBe(match[0]);
  });
  test.each([
    [
      "acyclic to self-cycle and back invalidates computed values",
      `const node = document.createElement("span");
     document.body.appendChild(node);
     node.style.cssText = "--a:serif;font-family:var(--a,monospace)";
     const acyclic = getComputedStyle(node).fontFamily;
     node.style.cssText = "--a:var(--a,serif);font-family:var(--a,monospace)";
     const cyclic = getComputedStyle(node).fontFamily;
     node.style.cssText = "--a:Noto Sans;font-family:var(--a,monospace)";
     return [acyclic, cyclic, getComputedStyle(node).fontFamily];`,
      ["serif", "monospace", "Noto Sans"],
    ],
    [
      "parent mutation and reparenting start a fresh resolution scope",
      `const parent = document.createElement("div");
     parent.style.fontFamily = "Noto Sans";
     document.body.appendChild(parent);
     const child = document.createElement("span");
     child.style.fontFamily = "var(--missing)";
     parent.appendChild(child);
     const first = getComputedStyle(child).fontFamily;
     parent.style.fontFamily = "serif";
     const changed = getComputedStyle(child).fontFamily;
     const other = document.createElement("div");
     other.style.fontFamily = "monospace";
     document.body.appendChild(other);
     other.appendChild(child);
     return [first, changed, getComputedStyle(child).fontFamily];`,
      ["Noto Sans", "serif", "monospace"],
    ],
    [
      "diamond dependencies retain shared values in either read-root order",
      `const node = document.createElement("span");
     document.body.appendChild(node);
     node.style.cssText = "--a:var(--b),var(--c);--b:var(--d);--c:var(--d);--d:serif;font-family:var(--a)";
     const first = getComputedStyle(node).fontFamily;
     node.style.fontFamily = "var(--c),var(--a)";
     const reversed = getComputedStyle(node).fontFamily;
     node.style.cssText = "--a:var(--b),var(--c);--b:var(--d);--c:var(--d);--d:var(--d);font-family:var(--a,monospace)";
     return [first, reversed, getComputedStyle(node).fontFamily];`,
      ["serif,serif", "serif,serif,serif", "monospace"],
    ],
  ] as const)("%s", (_name, script, expected) => {
    expect(probe<readonly string[]>(script)).toEqual(expected);
  });
}
