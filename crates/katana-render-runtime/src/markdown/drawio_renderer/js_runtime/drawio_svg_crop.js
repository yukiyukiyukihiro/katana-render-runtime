const KATANA_DRAWIO_EXTERNAL_IMAGE_EXPORT_BOTTOM_PADDING = 11;
const KATANA_DRAWIO_SHADOW_EXPORT_RIGHT_PADDING = 10;
const KATANA_DRAWIO_SHADOW_EXPORT_BOTTOM_PADDING = 11;
const KATANA_DRAWIO_DEVICE_SHADOW_EXPORT_BOTTOM_PADDING = 7;
const KATANA_DRAWIO_SOURCE_TOP_PADDING_LIMIT = 12;
const KATANA_DRAWIO_PAINT_EDGE_TOLERANCE = 2;

function katanaRemoveOversizedDrawioLabelBackgrounds(svg) {
  const sourceGeometry = new Map(
    katanaDrawioAllSourceGeometryEntries().map((entry) => [entry.id, entry]),
  );
  Array.from(svg.querySelectorAll("rect"))
    .filter((rect) => !katanaDrawioIsSourceShapeRect(rect, sourceGeometry))
    .filter(
      (rect) =>
        katanaIsDrawioTextLabelBackground(rect) || katanaIsDrawioPageSizedLabelBackground(rect),
    )
    .forEach(katanaRemoveDrawioNode);
}

function katanaDrawioIsSourceShapeRect(rect, sourceGeometry) {
  const entry = sourceGeometry.get(katanaDrawioElementCellId(rect));
  const width = Number(rect.getAttribute("width"));
  const height = Number(rect.getAttribute("height"));
  return Boolean(
    entry?.vertex &&
      !entry.edge &&
      Math.abs(entry.width - width) < 0.01 &&
      Math.abs(entry.height - height) < 0.01,
  );
}

function katanaRemoveDrawioNode(node) {
  node.parentNode?.removeChild(node);
}

function katanaIsDrawioPageSizedLabelBackground(rect) {
  return [
    katanaDrawioColorValue(rect, "fill") === "#ffffff",
    rect.getAttribute("stroke") === "none",
    katanaDrawioNodeWidth(rect) > katanaDrawioSvgBox(rect.ownerSVGElement).width * 0.5,
    katanaDrawioRectBelongsToSourceLabel(rect),
  ].every(Boolean);
}

function katanaDrawioRectBelongsToSourceLabel(rect) {
  const id = katanaDrawioElementCellId(rect);
  return katanaDrawioSourceLabelEntries().some((entry) => entry.id === id);
}

function katanaIsDrawioTextLabelBackground(rect) {
  return [
    katanaDrawioColorValue(rect, "fill") === "#ffffff",
    rect.getAttribute("stroke") === "none",
    katanaDrawioNodeWidth(rect) > 16,
    katanaHasDrawioTextSibling(rect),
    !katanaDrawioIsEdgeLabelBackground(rect),
  ].every(Boolean);
}

function katanaDrawioIsEdgeLabelBackground(rect) {
  const id = katanaDrawioElementCellId(rect);
  return [
    katanaDrawioIsHtmlClassDiagramSource(),
    katanaDrawioSourceLabelEntries().some((entry) => entry.id === id && entry.edge),
  ].every(Boolean);
}

function katanaHasDrawioTextSibling(rect) {
  return Array.from(rect.parentNode?.querySelectorAll("text") ?? []).length > 0;
}

function katanaDrawioColorValue(node, name) {
  return String(node.getAttribute(name) ?? "").toLowerCase();
}

function katanaCropDrawioSvgToContent(svg) {
  const stackedSketchSwimlaneBox = katanaDrawioStackedSketchSwimlaneCropBox(svg);
  katanaApplyDrawioCrop(svg, stackedSketchSwimlaneBox ?? katanaDrawioCropBox(svg));
  return Boolean(stackedSketchSwimlaneBox);
}

function katanaDrawioCropBox(svg) {
  const box =
    KATANA_DRAWIO_CROP_BOX_READERS[Number(katanaDrawioShouldMeasureRenderedContent(svg))](svg);
  if (katanaDrawioHasSourceAlignedBottomPageMargin(svg) && !katanaDrawioIsArrowComparisonSource()) {
    return katanaDrawioSourceAlignedTopPaddingBox(svg, box);
  }
  return katanaDrawioHasSymmetricImplicitPageMargin(svg) && !katanaDrawioIsArrowComparisonSource()
    ? box
    : katanaDrawioAlignedCropBox(svg, box);
}

function katanaDrawioStackedSketchSwimlaneCropBox(svg) {
  const board = katanaDrawioStackedSketchSwimlaneBoardEntry();
  const box = board ? katanaDrawioSourceCropBox(svg, [board]) : null;
  const frameBox = board ? katanaDrawioStackedSketchSwimlaneFrameBox(svg, board) : null;
  if (!box || !frameBox) {
    return null;
  }
  const strokeWidth = katanaDrawioSourceGeometryStrokeWidth(board);
  const leadingPadding = Math.floor(strokeWidth / 2);
  const trailingPadding = strokeWidth + 2 - leadingPadding;
  const cropBox = {
    x: frameBox.x - leadingPadding,
    y: frameBox.y - leadingPadding,
    width: box.width + leadingPadding + trailingPadding,
    height: box.height + leadingPadding + trailingPadding,
  };
  const contentBox = katanaDrawioStackedSketchSwimlaneCropContentBox(
    svg,
    katanaDrawioStackedSketchSwimlaneBoundaryPaintContext(board),
    cropBox,
    strokeWidth,
  );
  const containsContent = katanaDrawioCropBoxContainsContent(cropBox, contentBox);
  return containsContent ? cropBox : null;
}

function katanaDrawioStackedSketchSwimlaneFrameBox(svg, board) {
  const group = katanaDrawioCellGroup(svg, board.id);
  if (!group) {
    return null;
  }
  const candidates = ["path", "rect"]
    .flatMap((tagName) => katanaDrawioCellLocalElements(group, tagName))
    .filter((element) => katanaDrawioIsStackedSketchSwimlaneFrameElement(element, board))
    .map((element) => ({ element, box: katanaDrawioElementBoxWithoutCrispTranslate(element) }));
  return candidates.map(({ box }) => box).concat([null])[0];
}

function katanaDrawioIsStackedSketchSwimlaneFrameElement(element, board) {
  const box = katanaDrawioElementBox(element);
  const hasSourceWidth = Math.abs(box.width - board.width) <= Math.max(4, board.width * 0.02);
  const isTransparentHitRegion = [
    element.localName === "path",
    element.getAttribute("fill") === "none",
    element.getAttribute("stroke") === "none",
    element.getAttribute("pointer-events") === "all",
  ].every(Boolean);
  const isPlainBoardRect = [
    element.localName === "rect",
    Math.abs(box.height - board.height) <= Math.max(4, board.height * 0.02),
  ].every(Boolean);
  return [hasSourceWidth, isTransparentHitRegion || isPlainBoardRect].every(Boolean);
}

function katanaDrawioStackedSketchSwimlaneBoardEntry() {
  const entries = katanaDrawioSourceGeometryEntries();
  return entries.length === 1 && katanaDrawioIsStackedSketchSwimlaneBoard(entries[0])
    ? entries[0]
    : null;
}

function katanaDrawioCropBoxContainsContent(cropBox, contentBox) {
  const exportBox = {
    x: cropBox.x,
    y: cropBox.y,
    width: cropBox.width + 1,
    height: cropBox.height + 1,
  };
  return [
    contentBox.x >= exportBox.x,
    contentBox.y >= exportBox.y,
    katanaDrawioBoxRight(contentBox) <= katanaDrawioBoxRight(exportBox),
    katanaDrawioBoxBottom(contentBox) <= katanaDrawioBoxBottom(exportBox),
  ].every(Boolean);
}
