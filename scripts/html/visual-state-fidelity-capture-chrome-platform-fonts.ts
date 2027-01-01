import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import type { Page, Request, Response } from "playwright";
import type {
  ChromeFontObservation,
  ChromeResourceEntry,
  ChromeResourceRequest,
  ChromeSelectedFont,
} from "./visual-state-fidelity-chrome-font-identity-request";
import {
  accumulateChromeFont,
  chromeFontTextNodeIds,
} from "./visual-state-fidelity-json-resource-files";
export async function captureChromePlatformFonts(page: Page): Promise<ChromeFontObservation> {
  const session = await page.context().newCDPSession(page);
  try {
    await session.send("DOM.enable");
    await session.send("CSS.enable");
    const { root } = await session.send("DOM.getDocument", { depth: -1, pierce: true });
    const selected = new Map<string, ChromeSelectedFont>();
    const unknownReasons: string[] = [];
    // Chromiumの祖先node照会はlayoutの2層までなので、実TextNodeを個別に観測する。
    for (const nodeId of chromeFontTextNodeIds(root)) {
      const { fonts } = await session.send("CSS.getPlatformFontsForNode", { nodeId });
      for (const font of fonts) {
        if (font.glyphCount === 0) continue;
        const reason = accumulateChromeFont(selected, font);
        if (reason) unknownReasons.push(reason);
      }
    }
    const selectedFonts = [...selected.entries()]
      .sort(([left], [right]) => left.localeCompare(right))
      .map(([, font]) => font);
    if (selectedFonts.length === 0)
      unknownReasons.push("CDP reported no platform font with rendered glyphs");
    return { selectedFonts, unknownReasons };
  } catch (error) {
    return {
      selectedFonts: [],
      unknownReasons: [`CDP platform-font observation failed: ${String(error)}`],
    };
  } finally {
    await session.detach();
  }
}
export type ChromeFontReadiness = { status: "loaded" };
export async function awaitChromeFontsReady(page: Page): Promise<ChromeFontReadiness> {
  const status = await page.evaluate(async () => {
    await document.fonts.ready;
    return document.fonts.status;
  });
  if (status !== "loaded") throw new Error(`Chrome fonts are not ready: ${status}`);
  return { status: "loaded" };
}
export interface ChromeResourceProvenance {
  inventoryComplete: boolean;
  requests: ChromeResourceEntry[];
}
export function mainFrameDocument(request: Request, page: Page): boolean | undefined {
  if (!request.isNavigationRequest()) return false;
  try {
    return request.frame() === page.mainFrame();
  } catch {
    return undefined;
  }
}
function resourceBodyDirectory(
  capturePath: string,
  conditionId: string,
  sourceSha256: string,
): string {
  const label = conditionId.replace(/[^a-zA-Z0-9.-]+/g, "_");
  return path.join(path.dirname(capturePath), `${label}-resources-${sourceSha256}`);
}
function responseIsBodySuccess(
  request: ChromeResourceRequest,
): request is ChromeResourceRequest & { response: Response } {
  return (
    request.finished &&
    !request.failed &&
    request.response !== undefined &&
    request.response.status() >= 200 &&
    request.response.status() < 300
  );
}
async function persistChromeResourceBody(
  request: ChromeResourceRequest & { response: Response },
  directory: string,
  index: number,
): Promise<ChromeResourceEntry | undefined> {
  let body: Buffer;
  try {
    body = await request.response.body();
  } catch {
    return undefined;
  }
  const bytesSha256 = createHash("sha256").update(body).digest("hex");
  const bodyPath = path.join(directory, `${String(index).padStart(4, "0")}-${bytesSha256}.body`);
  fs.writeFileSync(bodyPath, body, { flag: "wx" });
  return { url: request.url, bodyPath, bytesSha256, loaded: true };
}
export async function collectChromeResourceBodies(input: {
  requests: ChromeResourceRequest[];
  resourceUrls: string[];
  capturePath: string;
  conditionId: string;
  sourceSha256: string;
  unresolved: boolean;
}): Promise<ChromeResourceProvenance> {
  const output = resourceBodyDirectory(input.capturePath, input.conditionId, input.sourceSha256);
  const requests: ChromeResourceEntry[] = [];
  let inventoryComplete = !input.unresolved;
  let outputPrepared = false;
  for (const request of input.requests) {
    if (request.mainDocument) continue;
    if (!responseIsBodySuccess(request)) {
      inventoryComplete = false;
      continue;
    }
    if (!outputPrepared) {
      fs.mkdirSync(output, { recursive: false });
      outputPrepared = true;
    }
    const saved = await persistChromeResourceBody(request, output, requests.length);
    if (!saved) inventoryComplete = false;
    else requests.push(saved);
  }
  if (input.resourceUrls.some((url) => !requests.some((request) => request.url === url)))
    inventoryComplete = false;
  return { inventoryComplete, requests };
}
