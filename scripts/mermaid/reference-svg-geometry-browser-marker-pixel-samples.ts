import type { Page } from "playwright";
export const markerBoundaryCases = [
  {
    path: "marker/the-marker-property-in-CSS.svg",
    points: [
      [141, 37],
      [216, 277],
      [21, 127],
      [261, 127],
      [66, 277],
      [143, 35],
      [143, 38],
    ],
    control: "scripts/mermaid/marker-direct-triangles.control.svg",
  },
  { path: "context/in-marker.svg", points: [[150, 15]], expected: [0, 0, 255, 255] },
  { path: "context/in-nested-use-and-marker.svg", points: [[150, 15]], expected: [0, 0, 255, 255] },
  {
    path: "context/on-shape-with-zero-size-bbox.svg",
    points: [[150, 277]],
    expected: [0, 64, 0, 128],
  },
] as const;
export async function markerPixelSamples(
  page: Page,
  bytes: Buffer,
  points: readonly (readonly [number, number])[],
) {
  return page.evaluate(
    async ({ source, points }) => {
      const bytes = Uint8Array.from(atob(source), (character) => character.charCodeAt(0));
      const url = URL.createObjectURL(new Blob([bytes], { type: "image/svg+xml" }));
      try {
        const image = new Image();
        image.src = url;
        await image.decode();
        const canvas = document.createElement("canvas");
        canvas.width = 300;
        canvas.height = 300;
        const context = canvas.getContext("2d");
        if (context === null) throw new Error("Canvas 2D context unavailable");
        context.drawImage(image, 0, 0, 300, 300);
        return points.map(([x, y]) => {
          const raw = Array.from(context.getImageData(x, y, 1, 1).data);
          const alpha = raw[3];
          if (alpha === undefined) throw new Error("RGBA alpha unavailable");
          const premultiplied = raw.map((channel, index) =>
            index === 3 ? channel : Math.round((channel * alpha) / 255),
          );
          return { x, y, raw, premultiplied };
        });
      } finally {
        URL.revokeObjectURL(url);
      }
    },
    { source: bytes.toString("base64"), points },
  );
}
