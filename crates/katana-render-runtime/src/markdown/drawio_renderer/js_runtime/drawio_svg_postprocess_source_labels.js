function katanaDrawioPlainSourceLabelBox(svg) {
  const ids = new Set(
    katanaDrawioSourceLabelEntries()
      .filter((entry) => !/<[^>]+>/.test(entry.value))
      .map((entry) => entry.id),
  );
  return katanaDrawioUnionBox(
    Array.from(svg.querySelectorAll("text"))
      .filter((text) => ids.has(katanaDrawioContentCellGroup(text)?.getAttribute("data-cell-id")))
      .map(katanaDrawioElementBox)
      .filter(katanaDrawioHasArea),
  );
}
function katanaDrawioSignificantOverflow(value) {
  return value > KATANA_DRAWIO_PAINT_EDGE_TOLERANCE ? Math.ceil(value) : 0;
}
function katanaDrawioSourceLeftLabelPadding(svg) {
  if (!katanaDrawioRequestSource().includes("mxgraph.aws")) {
    return 0;
  }
  return Math.ceil(
    Math.max(
      0,
      ...katanaDrawioSourceLabelEntries()
        .filter(katanaDrawioIsLeftSourceLabel)
        .filter((entry) => !katanaDrawioCellHasRenderedLabel(svg, entry.id))
        .map(katanaDrawioSourceLabelWidth),
    ),
  );
}
function katanaDrawioCellHasRenderedLabel(svg, id) {
  const group = katanaDrawioCellGroup(svg, id);
  return [group?.querySelector("text"), group?.querySelector("foreignObject")].some(Boolean);
}
function katanaDrawioIsLeftSourceLabel(entry) {
  return katanaDrawioStyleValue(entry.style, "labelPosition") === "left";
}
function katanaDrawioSourceLabelWidth(entry) {
  const fontSize = katanaDrawioFontSize(entry.style);
  return Math.max(
    0,
    ...katanaDrawioTextLines(entry.label).map((line) => {
      return String(line).trim().length * fontSize * 0.5;
    }),
  );
}
function katanaApplyDrawioHorizontalPadding(svg, leftPadding, rightPadding) {
  const box = katanaDrawioSvgBox(svg);
  globalThis.__katanaDrawioAppliedLeftPadding = leftPadding;
  if (leftPadding > 0) {
    katanaTranslateDrawioContent(svg, { x: -leftPadding, y: 0 });
  }
  const width = box.width + leftPadding + rightPadding;
  svg.setAttribute("viewBox", `0 0 ${width} ${box.height}`);
  svg.setAttribute("width", `${width}px`);
}
function katanaPadDrawioSvgForExportTopPadding(svg, contentCropApplied) {
  const box = katanaDrawioSvgBox(svg);
  const overflowPadding = [
    !contentCropApplied,
    katanaDrawioSourceIsDeviceTemplate(),
    katanaDrawioSourceHasPageBounds(),
    katanaDrawioRawRequestSource().includes("<mxfile"),
    katanaDrawioSourceMinimumTop() >= 0,
    katanaDrawioSourcePageScale() === 1,
  ].every(Boolean)
    ? katanaDrawioSignificantOverflow(box.y - katanaDrawioContentBox(svg).y)
    : 0;
  if (overflowPadding <= 0) return;
  katanaTranslateDrawioContent(svg, { x: 0, y: -overflowPadding });
  const height = box.height + overflowPadding;
  svg.setAttribute("viewBox", `${box.x} ${box.y} ${box.width} ${height}`);
  svg.setAttribute("height", `${height}px`);
}
function katanaNormalizeDrawioScaledWaypointTimelineCanvas(svg) {
  const source = katanaDrawioRequestSource();
  const model = source.match(/<mxGraphModel\b[^>]*>/)?.[0] ?? "";
  const pageScale = Number(model.match(/\bpageScale="([^"]+)"/)?.[1] ?? 1);
  if (
    ![
      source.includes("shape=cube;"),
      source.includes("shape=waypoint;"),
      Number.isFinite(pageScale),
      pageScale > 1,
    ].every(Boolean)
  ) {
    return;
  }
  const box = katanaDrawioSvgBox(svg);
  const width = box.width + 1;
  const height = box.height + Math.round(KATANA_DRAWIO_SOURCE_PAINT_PADDING_LIMIT * pageScale);
  svg.setAttribute("viewBox", `${box.x} ${box.y} ${width} ${height}`);
  svg.setAttribute("width", `${width}px`);
  svg.setAttribute("height", `${height}px`);
}
function katanaNormalizeDrawioFishboneCanvas(svg) {
  const source = katanaDrawioRequestSource();
  if (![katanaDrawioSourceHasRotatedShapes(), source.includes('value="PROBLEM"')].every(Boolean)) {
    return;
  }
  const box = katanaDrawioSvgBox(svg);
  const rightPadding = 14;
  const height = Math.max(1, box.height - 1);
  svg.setAttribute("viewBox", `${box.x} ${box.y} ${box.width + rightPadding} ${height}`);
  svg.setAttribute("width", `${box.width + rightPadding}px`);
  svg.setAttribute("height", `${height}px`);
}
function katanaNormalizeDrawioNetworkStencilCanvas(svg) {
  if (!katanaDrawioRequestSource().includes("mxgraph.networks.")) {
    return;
  }
  const box = katanaDrawioSvgBox(svg);
  const renderedBottom = Math.ceil(katanaDrawioBoxBottom(katanaDrawioContentBox(svg)) - box.y);
  const denseExportEdge = Number(katanaDrawioSourceCellCount() >= 100);
  katanaSetDrawioCanvasHeight(svg, box, Math.min(box.height - denseExportEdge, renderedBottom));
}
function katanaDrawioSourceCellCount() {
  return (katanaDrawioRequestSource().match(/<mxCell\b/g) ?? []).length;
}
function katanaNormalizeDrawioAwsTemplateCanvas(svg) {
  if (!katanaDrawioIsDeviceAwsTemplateSource()) {
    return;
  }
  const box = katanaDrawioSvgBox(svg);
  const contentBox = katanaDrawioContentBox(svg);
  if (katanaDrawioContentFillsPageCanvas(contentBox, box)) {
    const width = Math.ceil(Math.max(box.width, katanaDrawioBoxRight(contentBox)));
    const height = Math.ceil(Math.max(box.height, katanaDrawioBoxBottom(contentBox)));
    svg.setAttribute("viewBox", `${box.x} ${box.y} ${width} ${height}`);
    svg.setAttribute("width", `${width}px`);
    svg.setAttribute("height", `${height}px`);
    return;
  }
  const sourceBox = katanaDrawioSourceContentBox(svg);
  if (!sourceBox) {
    return;
  }
  katanaSetDrawioCanvasHeight(svg, box, sourceBox.height + 1);
}
function katanaAlignDrawioScaledFullPageBottom(svg) {
  const box = katanaDrawioSvgBox(svg);
  const sourcePaintBox = katanaDrawioSourcePaintBox(svg);
  if (!sourcePaintBox) {
    return;
  }
  if (
    ![
      katanaDrawioSourceIsDeviceTemplate(),
      katanaDrawioSourceHasPageBounds(),
      katanaDrawioSourcePageScale() > 1,
      sourcePaintBox.y > 0,
      Math.abs(sourcePaintBox.x - box.x) <= Number.EPSILON,
      Math.abs(katanaDrawioBoxRight(sourcePaintBox) - katanaDrawioBoxRight(box)) <= Number.EPSILON,
      Math.abs(katanaDrawioBoxBottom(sourcePaintBox) - katanaDrawioBoxBottom(box)) <=
        Number.EPSILON,
      katanaDrawioBoxBottom(katanaDrawioContentBox(svg)) > katanaDrawioBoxBottom(box),
    ].every(Boolean)
  ) {
    return;
  }
  katanaTranslateDrawioContent(svg, { x: 0, y: 1 });
}
