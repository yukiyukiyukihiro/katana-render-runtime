import { expect, test } from "bun:test";
import {
  DRAWIO_SERIALIZATION_CASES,
  htmlParserResult,
  serializationResult,
} from "./svg-normalizer-general-contract-fixture-serialization-result";
export function registerInnerHtmlSerializesOwn(): void {
  test("HTML parsing decodes equivalent NBSP references once for every diagram", () => {
    for (const diagramType of ["block", "classDiagram", "c4", "flowchart"]) {
      for (const input of ["&nbsp;", "&#160;", "&#xA0;", "&#XA0;", "\u00A0"]) {
        expect(htmlParserResult("parseInnerHtml(input)[0].textContent", input, diagramType)).toBe(
          "\u00A0",
        );
      }
    }
  });
  test("HTML parsing preserves escaped references after a single decode", () => {
    for (const input of ["&amp;nbsp;", "&#38;nbsp;", "&#x26;nbsp;"]) {
      expect(htmlParserResult("parseInnerHtml(input)[0].textContent", input)).toBe("&nbsp;");
    }
    expect(htmlParserResult("parseInnerHtml(input)[0].textContent", "&amp;amp;nbsp;")).toBe(
      "&amp;nbsp;",
    );
    expect(
      htmlParserResult("decodeHtmlEntities(input)", "&lt;&gt;&amp;&quot;&#39;&#xa;&#10;"),
    ).toBe("<>&\"'\n\n");
    expect(htmlParserResult("parseInnerHtml(input)[0].textContent", "&missing; &#x110000;")).toBe(
      "&missing; &#x110000;",
    );
  });
  test("HTML attributes decode once while direct text nodes preserve literal input", () => {
    for (const reference of ["&nbsp;", "&#160;", "&#xA0;", "\u00A0"]) {
      const input = `<span data-value="${reference}">value</span>`;
      expect(htmlParserResult('parseInnerHtml(input)[0].getAttribute("data-value")', input)).toBe(
        "\u00A0",
      );
    }
    for (const reference of ["&amp;nbsp;", "&#38;nbsp;", "&#x26;nbsp;"]) {
      const input = `<span data-value="${reference}">value</span>`;
      expect(htmlParserResult('parseInnerHtml(input)[0].getAttribute("data-value")', input)).toBe(
        "&nbsp;",
      );
    }
    for (const input of ["&nbsp;", "&#160;", "&#xA0;", "&amp;nbsp;", "\u00A0"]) {
      expect(htmlParserResult("new KatanaTextNode(input).textContent", input)).toBe(input);
    }
  });
  test("HTML parsing preserves special prototype property names as literal text and attributes", () => {
    for (const diagramType of ["block", "classDiagram", "c4", "flowchart"]) {
      for (const input of ["&constructor;", "&toString;", "&valueOf;", "&__proto__;"]) {
        expect(htmlParserResult("parseInnerHtml(input)[0].textContent", input, diagramType)).toBe(
          input,
        );
        const markup = `<span data-value="${input}">value</span>`;
        expect(
          htmlParserResult(
            'parseInnerHtml(input)[0].getAttribute("data-value")',
            markup,
            diagramType,
          ),
        ).toBe(input);
      }
    }
  });
  test("innerHTML escapes own literal text once and preserves TextNode serialization", () => {
    for (const [input, serialized] of [
      ["a&<b> &ouml;", "a&amp;&lt;b&gt; &amp;ouml;"],
      ["<![CDATA[a & b < c]]>", "&lt;![CDATA[a &amp; b &lt; c]]&gt;"],
    ] as const) {
      const result = serializationResult(
        `(() => {
      const div = document.createElement("div"); div.textContent = input;
      const text = document.createTextNode(input);
      return JSON.stringify([div.textContent, div.innerHTML, div.outerHTML, text.outerHTML]);
    })()`,
        input,
      );
      expect(result).toBe(
        JSON.stringify([input, serialized, `<div>${serialized}</div>`, serialized]),
      );
    }
  });
  test("innerHTML retains own text before appended br and hr for all Drawio entity cases", () => {
    for (const [property, input, text, serialized] of DRAWIO_SERIALIZATION_CASES) {
      const result = serializationResult(
        `(() => {
      const div = document.createElement("div"); div.${property} = input;
      div.setAttribute("data-entity-text", div.textContent);
      div.appendChild(document.createElement("br")); div.appendChild(document.createElement("hr"));
      return JSON.stringify([div.textContent, div.innerHTML, div.outerHTML]);
    })()`,
        input,
      );
      expect(result).toBe(
        JSON.stringify([
          text,
          `${serialized}<br/><hr/>`,
          `<div data-entity-text="${serialized}">${serialized}<br/><hr/></div>`,
        ]),
      );
    }
  });
  test("innerHTML serializes own and child text in order without duplicating or double escaping", () => {
    const result = serializationResult(
      `(() => {
    const div = document.createElement("div"); div.textContent = input;
    div.appendChild(document.createTextNode(" child&"));
    const span = document.createElement("span"); span.textContent = " nested<"; div.appendChild(span);
    const before = div.innerHTML; const text = div.textContent;
    div.innerHTML = before;
    return JSON.stringify([text, before, div.textContent, div.innerHTML]);
  })()`,
      "own&ouml;",
    );
    expect(result).toBe(
      JSON.stringify([
        "own&ouml; child& nested<",
        "own&amp;ouml; child&amp;<span> nested&lt;</span>",
        "own&ouml; child& nested<",
        "own&amp;ouml; child&amp;<span> nested&lt;</span>",
      ]),
    );
  });
}
