export interface DrawioRendererOptions {
  outputDir: string;
  drawioJs: string;
  resourcesDir: string;
  resourceManifest: string;
}
export interface DrawioRenderFixture {
  slug: string;
  source: string;
}
export interface DrawioGraph {
  getSvg(): SVGSVGElement;
  backgroundImage?: {
    src?: string;
    originalSrc?: string;
  } | null;
}
export interface DrawioViewer {
  graph: DrawioGraph;
  diagrams: Element[];
  getIndexById(id: string): number;
  getImageForGraphModel(model: Element): { src: string };
}
export interface DrawioGraphViewer {
  createViewerForElement(element: HTMLElement, callback: (viewer: DrawioViewer) => void): void;
}
export interface DrawioWindow extends Window {
  GraphViewer?: DrawioGraphViewer;
  Editor?: {
    parseDiagramNode(diagram: Element): Element;
  };
}
const DrawioSource = {
  prepare(source: string): string {
    const xml = source.trim().replace(/^<\?xml[^>]*>\s*/i, "");
    return DrawioSource.uncompressedModel(xml) ?? xml;
  },

  uncompressedModel(xml: string): string | null {
    if (/<mxfile(?:\s|>)/i.test(xml) && xml.includes("data:page/id,")) {
      return null;
    }
    const start = xml.indexOf("<mxGraphModel");
    const end = xml.indexOf("</mxGraphModel>");
    if (DrawioSource.hasModelRange(start, end)) {
      return xml.slice(start, end + "</mxGraphModel>".length);
    }
    return null;
  },

  hasModelRange(start: number, end: number): boolean {
    return [start >= 0, end >= start].every(Boolean);
  },
};
export function prepareDrawioSource(source: string): string {
  return DrawioSource.prepare(source);
}
