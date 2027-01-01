import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { chromium } from "playwright";
import {
  INTERACTIONS,
  type InteractionName,
  type InteractionReport,
  type InteractionState,
  type InteractionSuiteOptions,
  type InteractionSuiteResult,
  sha256,
} from "./interaction-suite-options";
import { waitForAssets } from "./reference-capture";
export async function captureChrome(options: InteractionSuiteOptions): Promise<InteractionReport> {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    fs.mkdirSync(options.outputDir, { recursive: true });
    const context = await browser.newContext({
      viewport: { width: options.width, height: options.height },
      deviceScaleFactor: options.scale,
      colorScheme: "light",
    });
    const page = await context.newPage();
    const failedRequests: string[] = [];
    page.on("requestfailed", (request) => failedRequests.push(request.url()));
    await page.goto(pathToFile(options.htmlPath), { waitUntil: "networkidle" });
    await waitForAssets(page, failedRequests, "natural-width");
    const states: Partial<InteractionState> = {};
    await page.locator("a[data-krr-link], a[href]").first().click();
    await page.waitForLoadState("networkidle").catch(() => undefined);
    states.link = { url: page.url() };
    await page.screenshot({ path: path.join(options.outputDir, "link.png") });

    await page.goto(pathToFile(options.htmlPath), { waitUntil: "networkidle" });
    await waitForAssets(page, failedRequests, "natural-width");
    states.scroll = await page.evaluate(() => {
      window.scrollTo({ top: 600, left: 0, behavior: "instant" });
      return {
        scrollY: window.scrollY,
        contentHeight: document.documentElement.scrollHeight,
        viewportHeight: window.innerHeight,
      };
    });
    await page.screenshot({ path: path.join(options.outputDir, "scroll.png") });

    await page.goto(pathToFile(options.htmlPath), { waitUntil: "networkidle" });
    await waitForAssets(page, failedRequests, "natural-width");
    const form = page.locator("form").first();
    await form.locator("input, textarea").first().fill("ok");
    await form.locator("button[type=submit], input[type=submit]").first().click();
    states.form = await page.evaluate(() => ({
      value:
        (
          document.querySelector("form input, form textarea") as
            | HTMLInputElement
            | HTMLTextAreaElement
            | null
        )?.value ?? "",
      result: document.querySelector("[data-krr-result]")?.textContent?.trim() ?? "",
    }));
    await page.screenshot({ path: path.join(options.outputDir, "form.png") });

    await page.goto(pathToFile(options.htmlPath), { waitUntil: "networkidle" });
    await waitForAssets(page, failedRequests, "natural-width");
    await page.locator("button[data-krr-action], [data-krr-action]").first().click();
    states.js = await page.evaluate(() => {
      const action = document.querySelector("button[data-krr-action], [data-krr-action]");
      const expanded = action?.getAttribute("aria-expanded");
      return {
        expanded: expanded === null ? null : expanded === "true",
        result: document.querySelector("[data-krr-result]")?.textContent?.trim() ?? "",
      };
    });
    await page.screenshot({ path: path.join(options.outputDir, "js.png") });
    const report: InteractionReport = {
      inputSha256: sha256(options.htmlPath),
      browser: {
        name: "Google Chrome",
        version: browser.version(),
        viewport: { width: options.width, height: options.height },
        scale: options.scale,
      },
      states,
    };
    fs.writeFileSync(
      path.join(options.outputDir, "chrome-interactions.json"),
      `${JSON.stringify(report, null, 2)}\n`,
    );
    return report;
  } finally {
    await browser.close();
  }
}
function pathToFile(filePath: string): string {
  return pathToFileURL(filePath).href;
}
export function compareInteractionStates(
  chrome: Partial<InteractionState>,
  krr: Partial<InteractionState>,
): InteractionSuiteResult["comparisons"] {
  return Object.fromEntries(
    INTERACTIONS.map((name) => {
      const left = chrome[name];
      const right = krr[name];
      const mismatches: string[] = [];
      if (left === undefined || right === undefined) mismatches.push("state missing");
      else if (!sameInteractionState(name, left, right))
        mismatches.push(`Chrome=${JSON.stringify(left)} KRR=${JSON.stringify(right)}`);
      return [name, { passed: mismatches.length === 0, mismatches }];
    }),
  ) as InteractionSuiteResult["comparisons"];
}
function sameInteractionState(
  name: InteractionName,
  left: InteractionState[InteractionName],
  right: InteractionState[InteractionName],
): boolean {
  switch (name) {
    case "link":
      return (left as InteractionState["link"]).url === (right as InteractionState["link"]).url;
    case "scroll": {
      const leftScroll = left as InteractionState["scroll"];
      const rightScroll = right as InteractionState["scroll"];
      return (
        leftScroll.scrollY === rightScroll.scrollY &&
        leftScroll.contentHeight === rightScroll.contentHeight &&
        leftScroll.viewportHeight === rightScroll.viewportHeight
      );
    }
    case "form":
      return (
        (left as InteractionState["form"]).value === (right as InteractionState["form"]).value &&
        (left as InteractionState["form"]).result === (right as InteractionState["form"]).result
      );
    case "js":
      return (
        (left as InteractionState["js"]).expanded === (right as InteractionState["js"]).expanded &&
        (left as InteractionState["js"]).result === (right as InteractionState["js"]).result
      );
  }
}
