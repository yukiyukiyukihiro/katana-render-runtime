import { afterAll, beforeAll, describe, expect, test } from "bun:test";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { FixtureRepository } from "./diagram_update_fixtures";
import { PlaywrightLoader } from "./official-renderer";
import { resolveOfficialRendererAssetInputs } from "./official-renderer-asset-inputs";
import {
  expectLoadedBefore,
  expectOnlyDoubleQuoteInsertions,
  expectSourcePreserved,
  runtimeScriptNames,
} from "./official-renderer-i18n-fixture-double-quote-insertions";
import {
  closeRawMermaidBrowser,
  cwd,
  evaluateRawMermaidFixture,
  mermaidJs,
  rawMermaidTestCases,
  session,
} from "./official-renderer-i18n-fixture-evaluate-raw-mermaid";
export function registerRawMermaidParserTry(): void {
  test("公式参照生成は Mermaid normalizer の依存ファイルを利用側より先に読む", () => {
    expectLoadedBefore("svg_path_bezier_bounds.js", "svg_path_bounds.js");
    expect(runtimeScriptNames).not.toContain("svg_class_layout_fixes.js");
    expect(runtimeScriptNames).toContain("svg_class_fixes.js");
    expectLoadedBefore("svg_flowchart_fixture_layout_fixes.js", "svg_normalize.js");
    expectLoadedBefore("svg_block_fixture_layout_fixes.js", "svg_normalize.js");
    expectLoadedBefore("svg_er_fixture_layout_fixes.js", "svg_normalize.js");
    expectLoadedBefore("svg_c4_context_full_fixture_layout.js", "svg_review_fixes.js");
    expectLoadedBefore("svg_mindmap_layout_fixes.js", "svg_diagram_normalizers.js");
    expectLoadedBefore("svg_requirement_localized_fixes.js", "svg_visual_fixes.js");
    expectLoadedBefore("svg_sequence_activation_fixes.js", "svg_normalize.js");
  });
  test.each([
    "sankey-beta\n原料,加工,10\n加工,製品,8\n",
    "sankey-beta\nsource,target,10\n",
    "---\ntitle: 日本語\n---\nsankey-beta\n原料,製品,10\n",
  ])("patched Sankey parser receives the original source unchanged: %s", (source) => {
    expectSourcePreserved(source);
  });
  test.each([
    "19-01-requirement-diagram",
    "19-02-requirement-diagram",
    "26-01-wardley-beta",
    "26-02-wardley-beta",
    "27-02-xy",
    "09-01-architecture-beta",
    "09-02-architecture-beta",
  ])("Japanese source reaches the vendor unchanged: %s", (slug) => {
    const fixture = new FixtureRepository("tests/fixtures/mermaid/ja").read(`${slug}.md`);
    expectSourcePreserved(fixture.source);
  });
  test.each([
    ["quote insertion", "label", '"label"', true],
    ["emoji quote insertion", "😀", '"😀"', true],
    ["existing quote with additional quote", '"😀"', '""😀"', true],
    ["empty source", "", "", true],
    ["original quote deletion", 'label "x"', "label x", false],
    ["character replacement", "label x", "label y", false],
    ["coordinate numeric change", "x: 1", "x: 2", false],
    ["trailing character omission", "label", "labe", false],
    ["emoji non-quote insertion", "😀", "x😀", false],
  ] as const)("quote-only guard: %s", (_name, negative, positive, accepted) => {
    const check = () => expectOnlyDoubleQuoteInsertions(negative, positive);
    if (accepted) {
      expect(check).not.toThrow();
    } else {
      expect(check).toThrow();
    }
  });
  test("default reference asset uses the same versioned vendor bytes as the product", () => {
    const cwd = path.resolve(import.meta.dir, "../..");
    const inputs = resolveOfficialRendererAssetInputs([], {}, cwd, "/unused-home");
    expect(inputs.mermaidJs).toBe(
      path.join(
        cwd,
        "crates/katana-render-runtime/vendor/mermaid/12.3.0-krr.pr6823.1/mermaid.min.js",
      ),
    );
  });
  describe("raw Mermaid parser", () => {
    beforeAll(async () => {
      try {
        const { chromium } = await new PlaywrightLoader().load();
        session.browser = await chromium.launch({ headless: true });
        session.page = await session.browser.newPage({
          viewport: { width: 1520, height: 845 },
          deviceScaleFactor: 1,
        });
        await session.page.setContent("<!doctype html><html><body></body></html>", {
          waitUntil: "load",
        });
        await session.page.addScriptTag({ path: mermaidJs });
      } catch (error) {
        try {
          await closeRawMermaidBrowser();
        } catch (closeError) {
          throw new AggregateError([error, closeError], "Mermaid browser setup and cleanup failed");
        }
        throw error;
      }
    });

    afterAll(async () => {
      await closeRawMermaidBrowser();
    });

    test.each(rawMermaidTestCases)(
      "keeps the original Japanese syntax cases rejected: %s",
      async (slug, fixture) => {
        const result = await evaluateRawMermaidFixture(fixture);
        expect(result.positive.accepted, `${slug} quoted fixture`).toBe(true);
        expect(result.positiveSource, `${slug} vendor input`).toBe(fixture.positive);
        expectOnlyDoubleQuoteInsertions(fixture.negative, fixture.positive);
        expect(result.positiveTitleText, `${slug} rendered title`).toBe(fixture.expectedTitle);
        expect(result.negative.accepted, `${slug} original fixture`).toBe(false);
        expect(result.negative.error, `${slug} original parser error`).not.toBe("");
        const negativePath = path.join(
          cwd,
          "tests/fixtures/mermaid/invalid-unquoted-ja",
          `${slug}.md`,
        );
        expect(
          createHash("sha256").update(fs.readFileSync(negativePath)).digest("hex"),
          `${slug} original fixture SHA-256`,
        ).toBe(fixture.negativeSha256);
      },
    );
  });
}
