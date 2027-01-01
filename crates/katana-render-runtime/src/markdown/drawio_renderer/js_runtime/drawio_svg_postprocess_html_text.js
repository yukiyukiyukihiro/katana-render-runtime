function katanaDrawioHtmlTextBottomEstimate(foreignObject) {
  return (
    katanaDrawioHtmlTextOuterTop(foreignObject) +
    katanaDrawioHtmlTextContentFontSize(foreignObject) +
    3
  );
}
function katanaDrawioHtmlTextOuterTop(foreignObject) {
  return [...Array.from(foreignObject.querySelectorAll("div"))]
    .map((div) =>
      katanaDrawioStylePropertyValue(String(div.getAttribute("style") ?? ""), "padding-top"),
    )
    .filter(Boolean)
    .map(katanaDrawioCssPixels)
    .filter(Number.isFinite)
    .concat([Number.NaN])[0];
}
function katanaDrawioHtmlTextContentFontSize(foreignObject) {
  return [...Array.from(foreignObject.querySelectorAll("div"))]
    .filter((div) => div.getAttribute("data-katana-drawio-html-text") === "content")
    .map((div) =>
      katanaDrawioStylePropertyValue(String(div.getAttribute("style") ?? ""), "font-size"),
    )
    .filter(Boolean)
    .map(katanaDrawioCssPixels)
    .filter(Number.isFinite)
    .concat([Number.NaN])[0];
}
function katanaDrawioInheritedFontSize(node) {
  return [
    katanaDrawioElementCellFontSize(node),
    ...katanaDrawioElementAncestors(node).map(katanaDrawioNodeFontSize),
  ]
    .filter(Number.isFinite)
    .concat([0])[0];
}
function katanaDrawioElementCellFontSize(node) {
  return Number(katanaDrawioElementCellStyleValue(node, "fontSize"));
}
function katanaDrawioNodeFontSize(node) {
  return katanaDrawioCssPixels(node?.getAttribute?.("font-size"));
}
function katanaInstallDrawioPageBackground(svg) {
  const box = katanaDrawioSvgBox(svg);
  const color = katanaDrawioPageBackgroundColor(svg);
  if (!color) {
    return;
  }
  const rect = katanaCreateDrawioBackgroundRect(box, color);
  katanaSetDrawioPageBackgroundStyle(svg, color);
  svg.insertBefore(rect, svg.firstChild);
}
function katanaDrawioPageBackgroundColor(svg) {
  return [
    katanaDrawioStyleBackground(svg.getAttribute("style")),
    katanaDrawioRequestBackground(),
  ].filter(katanaIsVisibleDrawioBackground)[0];
}
function katanaDrawioRequestBackground() {
  return globalThis.__katanaDrawioRequest?.background ?? "";
}
function katanaDrawioStyleBackground(style) {
  const match = String(style).match(/background(?:-color)?:\s*([^;]+)/);
  return [match].filter(Boolean).map(katanaDrawioMatchValue).concat([""])[0];
}
function katanaDrawioMatchValue(match) {
  return match[1].trim();
}
function katanaIsVisibleDrawioBackground(color) {
  return !["", "transparent"].includes(String(color).toLowerCase());
}
function katanaSetDrawioPageBackgroundStyle(svg, color) {
  svg.setAttribute("style", `background: ${color}; background-color: ${color};`);
}
function katanaCreateDrawioBackgroundRect(box, color) {
  const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
  rect.setAttribute("data-katana-drawio-background", "true");
  rect.setAttribute("x", box.x);
  rect.setAttribute("y", box.y);
  rect.setAttribute("width", box.width);
  rect.setAttribute("height", box.height);
  rect.setAttribute("fill", color);
  return rect;
}
function katanaDrawioSvgBox(svg) {
  return katanaParsedDrawioViewBox(svg.getAttribute("viewBox")) ?? katanaDrawioSizeBox(svg);
}
function katanaParsedDrawioViewBox(value) {
  const parts = String(value).trim().split(/\s+/).map(Number);
  return [parts].filter(katanaIsDrawioBoxParts).map(katanaDrawioBoxFromParts).concat([null])[0];
}
function katanaIsDrawioBoxParts(parts) {
  return [parts.length === 4, parts.every(Number.isFinite)].every(Boolean);
}
function katanaDrawioBoxFromParts(parts) {
  return { x: parts[0], y: parts[1], width: parts[2], height: parts[3] };
}
function katanaDrawioSizeBox(svg) {
  return {
    x: 0,
    y: 0,
    width: katanaDrawioCssPixels(svg.getAttribute("width")),
    height: katanaDrawioCssPixels(svg.getAttribute("height")),
  };
}
function katanaDrawioCssPixels(value) {
  const pixels = Number(String(value).replace(/px$/, ""));
  return [pixels].filter(Number.isFinite).concat([0])[0];
}
