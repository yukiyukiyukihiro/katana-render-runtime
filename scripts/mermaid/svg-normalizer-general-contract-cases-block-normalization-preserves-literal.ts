import { expect, test } from "bun:test";
import {
  createNormalizer,
  serializationResult,
} from "./svg-normalizer-general-contract-fixture-serialization-result";
export function registerBlockNormalizationPreservesLiteral(): void {
  test("innerHTML preserves own text and style through shallow and deep element clones", () => {
    const result = serializationResult(
      `(() => {
    const div = document.createElement("div"); div.textContent = input;
    div.style.setProperty("color", "red");
    div.appendChild(document.createElement("br")); div.appendChild(document.createElement("hr"));
    const shallow = div.cloneNode(); const deep = div.cloneNode(true);
    const style = document.createElement("style"); style.textContent = input;
    return JSON.stringify([shallow.innerHTML, deep.innerHTML, deep.outerHTML, style.outerHTML]);
  })()`,
      "a&<b>",
    );
    expect(result).toBe(
      JSON.stringify([
        "a&amp;&lt;b&gt;",
        "a&amp;&lt;b&gt;<br/><hr/>",
        '<div style="color: red;">a&amp;&lt;b&gt;<br/><hr/></div>',
        "<style>a&amp;&lt;b&gt;</style>",
      ]),
    );
  });
  test("block normalization preserves literal SVG text and actual NBSP without HTML reinterpretation", () => {
    const normalize = createNormalizer();
    for (const diagramType of ["block", "flowchart", "classDiagram"]) {
      for (const text of [
        "&amp;nbsp;",
        "&amp;amp;nbsp;",
        "&#38;nbsp;",
        "&amp;#160;",
        "&amp;#xA0;",
        "&amp;ouml;",
        "&amp;amp;ouml;",
        "\u00a0",
        "&#160;",
        "&#xA0;",
      ]) {
        const input = `<svg aria-roledescription="${diagramType}" viewBox="-7 9 137 53"><text x="17" y="29">${text}</text><rect x="11" y="13" width="23" height="31"/><path d="M19,23L37,41"/></svg>`;
        expect(normalize("katanaNormalizeBlockSvg", input)).toBe(input);
        expect(
          normalize("katanaNormalizeBlockSvg", input, "block-beta\nrenamed_id[changed label]"),
        ).toBe(input);
      }
    }
  });
}
