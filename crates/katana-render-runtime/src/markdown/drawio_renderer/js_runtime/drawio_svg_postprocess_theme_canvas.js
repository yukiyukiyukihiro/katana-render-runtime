function katanaDrawioHasDarkCubePageTop() {
  return [
    katanaDrawioSourceHasPageBounds(),
    /<mxGraphModel\b[^>]*\bbackground="#1A1A1A"/i.test(katanaDrawioRequestSource()),
    katanaDrawioRequestSource().includes("shape=cube;"),
  ].every(Boolean);
}
function katanaDrawioAppliedLeftPadding() {
  return Number(globalThis.__katanaDrawioAppliedLeftPadding ?? 0);
}
function katanaAlignDrawioPageSvgToSourceOrigin(svg) {
  if (!katanaDrawioSourceHasPageBounds()) {
    return false;
  }
  if (!katanaDrawioShouldAlignPageSourceOrigin()) {
    return false;
  }
  const entries = katanaDrawioSourceVertexGeometryEntries();
  const sourceBox = katanaDrawioUnionBox(entries);
  const origin = katanaDrawioMeasuredSourceOrigin(svg, entries);
  if (!katanaCanAlignDrawioPageSourceOrigin(sourceBox, origin)) {
    return false;
  }
  const offset = sourceBox.x - origin.x;
  const box = katanaDrawioSvgBox(svg);
  const width = Math.max(1, Math.round(box.width - offset));
  katanaTranslateDrawioContent(svg, { x: offset, y: 0 });
  svg.setAttribute("viewBox", `${box.x} ${box.y} ${width} ${box.height}`);
  svg.setAttribute("width", `${width}px`);
  return true;
}
function katanaDrawioShouldAlignPageSourceOrigin() {
  return [
    katanaDrawioSourceIsDeviceTemplate(),
    katanaDrawioSourceHasPageBounds(),
    katanaDrawioSourceHasTransparentPageBackground(),
    katanaDrawioSourceModelCount() === 1,
    katanaDrawioSourcePageScale() === 1,
    katanaDrawioSourceIncludesImageShape(),
  ].every(Boolean);
}
function katanaDrawioSourcePageScale() {
  const match = katanaDrawioRequestSource().match(/<mxGraphModel\b[^>]*\bpageScale="([^"]+)"/);
  return match ? Number(match[1]) : 1;
}
function katanaDrawioSourceIncludesImageShape() {
  return /(?:^|[;"])shape=image(?:;|")/.test(katanaDrawioRequestSource());
}
function katanaCanAlignDrawioPageSourceOrigin(sourceBox, origin) {
  return [
    sourceBox,
    origin,
    Number.isFinite(sourceBox?.x),
    Number.isFinite(origin?.x),
    sourceBox?.x > 0,
    sourceBox?.x - origin?.x > KATANA_DRAWIO_SOURCE_PAINT_PADDING_LIMIT,
  ].every(Boolean);
}
function katanaPadDrawioSvgForTextBottomOverflow(svg, pageSourceOriginAligned) {
  const box = katanaDrawioSvgBox(svg);
  const renderedBottom = katanaDrawioBoxBottom(katanaDrawioContentBox(svg));
  if (
    !pageSourceOriginAligned &&
    renderedBottom <= katanaDrawioBoxBottom(box) + KATANA_DRAWIO_PAINT_EDGE_TOLERANCE
  ) {
    return;
  }
  const bottom = Math.ceil(
    Math.max(
      box.y + box.height,
      katanaDrawioRequestSource().includes("mxgraph.cisco") ? renderedBottom : box.y + box.height,
      ...katanaDrawioTextBottomEstimates(svg),
      ...katanaDrawioHtmlTextBottomEstimates(svg),
    ),
  );
  const height = bottom - box.y;
  if (height <= box.height) {
    return;
  }
  svg.setAttribute("viewBox", `${box.x} ${box.y} ${box.width} ${height}`);
  svg.setAttribute("height", `${height}px`);
}
function katanaDrawioTextBottomEstimates(svg) {
  return Array.from(svg.querySelectorAll("text"))
    .filter(katanaDrawioTextNeedsBottomEstimate)
    .map(katanaDrawioTextBottomEstimate)
    .filter(Number.isFinite);
}
function katanaDrawioTextBottomEstimate(text) {
  if (text.querySelectorAll("tspan").length > 1) {
    const box = katanaDrawioElementBox(text);
    const bottom = katanaDrawioBoxBottom(box);
    if (Number.isFinite(bottom)) {
      return bottom;
    }
  }
  const baselines = Array.from(text.querySelectorAll("tspan"))
    .map((tspan) => Number(tspan.getAttribute("y")))
    .filter(Number.isFinite);
  const baseline = Math.max(Number(text.getAttribute("y")) || 0, ...baselines);
  return baseline + katanaDrawioInheritedFontSize(text) + 3;
}
function katanaDrawioTextNeedsBottomEstimate(text) {
  if (katanaDrawioHasEquivalentHtmlAlternative(text)) {
    return false;
  }
  const group = katanaDrawioContentCellGroup(text);
  const hasMultipleNativeLines = text.querySelectorAll("tspan").length > 1;
  if (hasMultipleNativeLines) {
    return true;
  }
  return ![
    group?.querySelector("foreignObject"),
    katanaDrawioCellHasCompleteNativeText(group),
  ].every(Boolean);
}
function katanaDrawioHasEquivalentHtmlAlternative(text) {
  if (text.localName !== "text") {
    return false;
  }
  const parent = text.parentNode;
  if (parent?.localName !== "switch") {
    return false;
  }
  const foreignObject = Array.from(parent.children).find(
    (child) => child.localName === "foreignobject",
  );
  // WHY: span/brを含むHTMLはネイティブのrich-label経路で描画されるため、
  // 代替SVG文字列の仮折返しを実際の描画範囲へ加算しない。
  if (!foreignObject?.querySelector("span, br")) {
    return false;
  }
  const normalize = (value) => String(value ?? "").replace(/\s+/gu, "");
  const html = normalize(foreignObject.textContent);
  return html.length > 0 && html === normalize(text.textContent);
}
function katanaDrawioHtmlTextBottomEstimates(svg) {
  return Array.from(svg.querySelectorAll("foreignObject"))
    .filter(katanaDrawioHtmlTextNeedsBottomEstimate)
    .map(katanaDrawioHtmlTextBottomEstimate)
    .filter(Number.isFinite);
}
function katanaDrawioHtmlTextNeedsBottomEstimate(foreignObject) {
  const group = katanaDrawioContentCellGroup(foreignObject);
  return !katanaDrawioCellHasCompleteNativeText(group);
}
function katanaDrawioCellHasCompleteNativeText(group) {
  const id = group?.getAttribute("data-cell-id");
  const entry = katanaDrawioSourceLabelEntries().find((candidate) => candidate.id === id);
  if (!group || !entry) {
    return false;
  }
  const content = katanaDrawioCellLocalElements(group, "text")
    .map((text) => String(text.textContent ?? ""))
    .join(" ");
  return katanaDrawioTextLines(entry.label)
    .map((line) => line.trim())
    .filter(Boolean)
    .every((line) => content.includes(line));
}
