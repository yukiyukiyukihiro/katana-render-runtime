import type { Page, Request, Response } from "playwright";
import {
  type ChromeResourceProvenance,
  collectChromeResourceBodies,
  mainFrameDocument,
} from "./visual-state-fidelity-capture-chrome-platform-fonts";
import type { ChromeResourceRequest } from "./visual-state-fidelity-chrome-font-identity-request";
export class ChromeResourceBodyCollector {
  private readonly requests = new Map<Request, ChromeResourceRequest>();
  private unresolved = false;
  private readonly onRequest = (request: Request): void => {
    const mainDocument = mainFrameDocument(request, this.page);
    if (mainDocument === undefined) this.unresolved = true;
    this.requests.set(request, {
      url: request.url(),
      mainDocument: mainDocument === true,
      finished: false,
      failed: false,
    });
  };
  private readonly onResponse = (response: Response): void => {
    const request = this.requests.get(response.request());
    if (!request) this.unresolved = true;
    else request.response = response;
  };
  private readonly onRequestFinished = (request: Request): void => {
    const observed = this.requests.get(request);
    if (!observed) this.unresolved = true;
    else observed.finished = true;
  };
  private readonly onRequestFailed = (request: Request): void => {
    const observed = this.requests.get(request);
    if (!observed) this.unresolved = true;
    else observed.failed = true;
  };

  constructor(
    private readonly page: Page,
    private readonly conditionId: string,
    private readonly sourceSha256: string,
    private readonly capturePath: string,
  ) {
    if (!/^[a-f0-9]{64}$/.test(sourceSha256) || conditionId.length === 0)
      throw new Error("Chrome resource identity is invalid");
    page.on("request", this.onRequest);
    page.on("response", this.onResponse);
    page.on("requestfinished", this.onRequestFinished);
    page.on("requestfailed", this.onRequestFailed);
  }

  async finish(resourceUrls: string[]): Promise<ChromeResourceProvenance> {
    this.detach();
    return collectChromeResourceBodies({
      requests: [...this.requests.values()],
      resourceUrls,
      capturePath: this.capturePath,
      conditionId: this.conditionId,
      sourceSha256: this.sourceSha256,
      unresolved: this.unresolved,
    });
  }

  private detach(): void {
    this.page.removeListener("request", this.onRequest);
    this.page.removeListener("response", this.onResponse);
    this.page.removeListener("requestfinished", this.onRequestFinished);
    this.page.removeListener("requestfailed", this.onRequestFailed);
  }
}
