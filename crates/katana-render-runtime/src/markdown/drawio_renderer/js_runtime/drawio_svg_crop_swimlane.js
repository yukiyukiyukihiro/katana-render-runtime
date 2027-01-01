function katanaDrawioStackedSketchSwimlaneCropContentBox(
  svg,
  boundaryPaintContext,
  cropBox,
  strokeWidth,
) {
  const exportBox = {
    x: cropBox.x,
    y: cropBox.y,
    width: cropBox.width + 1,
    height: cropBox.height + 1,
  };
  const elements = katanaDrawioCropContentElements(svg).filter(
    (element) =>
      !katanaDrawioIsContainedStackedSketchSwimlaneBoundaryPaint(
        element,
        boundaryPaintContext,
        exportBox,
        strokeWidth,
      ),
  );
  const boxes = elements.map(katanaDrawioElementBox).filter(katanaDrawioHasArea);
  return katanaDrawioUnionBox(boxes) ?? katanaDrawioEmptyContentBox();
}
function katanaDrawioCropContentElements(svg) {
  return katanaDrawioContentElements(svg).concat(
    Array.from(svg.querySelectorAll("text")).filter(katanaIsWrappedDrawioHtmlFallbackText),
  );
}
function katanaDrawioIsContainedStackedSketchSwimlaneBoundaryPaint(
  element,
  boundaryPaintContext,
  exportBox,
  strokeWidth,
) {
  if (
    ![
      element.localName === "path",
      katanaDrawioIsStackedSketchSwimlaneBoundaryPaint(element, boundaryPaintContext),
    ].every(Boolean)
  ) {
    return false;
  }
  const box = katanaDrawioElementBox(element);
  const roughStrokeOverhang = Math.max(1, strokeWidth / 2);
  return [
    box.x >= exportBox.x - roughStrokeOverhang,
    box.y >= exportBox.y - roughStrokeOverhang,
    katanaDrawioBoxRight(box) <= katanaDrawioBoxRight(exportBox) + roughStrokeOverhang,
    katanaDrawioBoxBottom(box) <= katanaDrawioBoxBottom(exportBox) + roughStrokeOverhang,
  ].every(Boolean);
}
function katanaDrawioIsStackedSketchSwimlaneBoundaryPaint(element, boundaryPaintContext) {
  const cellId = katanaDrawioContentCellGroup(element)?.getAttribute("data-cell-id");
  const isBoardStroke = [
    cellId === boundaryPaintContext.boardId,
    ![null, "", "none"].includes(element.getAttribute("stroke")),
  ].every(Boolean);
  const isBoardOrColumnRoughFill = [
    ![null, "", "none"].includes(element.getAttribute("fill")),
    cellId === boundaryPaintContext.boardId || boundaryPaintContext.columnIds.has(cellId),
  ].every(Boolean);
  return isBoardStroke || isBoardOrColumnRoughFill;
}
function katanaDrawioStackedSketchSwimlaneBoundaryPaintContext(board) {
  return {
    boardId: board.id,
    columnIds: new Set(
      katanaDrawioAllSourceGeometryEntries()
        .filter((entry) => katanaDrawioIsStackedSketchSwimlaneColumn(entry, board))
        .map((entry) => entry.id),
    ),
  };
}
function katanaDrawioIsStackedSketchSwimlaneBoard(entry) {
  const style = KATANA_DRAWIO_SOURCE_CELL_STYLE_CACHE.get(entry.id) ?? new Map();
  return [
    katanaDrawioSourceHasPageBounds(),
    entry.vertex,
    style.has("swimlane"),
    style.get("childLayout") === "stackLayout",
    style.get("horizontalStack") === "1",
    style.get("sketch") === "1",
    katanaDrawioStackedSketchSwimlaneColumnCount(entry) >= 2,
  ].every(Boolean);
}
function katanaDrawioStackedSketchSwimlaneColumnCount(board) {
  return katanaDrawioAllSourceGeometryEntries().filter((entry) =>
    katanaDrawioIsStackedSketchSwimlaneColumn(entry, board),
  ).length;
}
function katanaDrawioIsStackedSketchSwimlaneColumn(entry, board) {
  const style = KATANA_DRAWIO_SOURCE_CELL_STYLE_CACHE.get(entry.id) ?? new Map();
  return [
    entry.parent === board.id,
    entry.vertex,
    entry.x >= 0,
    entry.y >= 0,
    katanaDrawioBoxRight(entry) <= board.width,
    katanaDrawioBoxBottom(entry) <= board.height,
    style.has("swimlane"),
    style.get("childLayout") === "stackLayout",
    style.get("horizontalStack") === "0",
    style.get("sketch") === "1",
  ].every(Boolean);
}
const KATANA_DRAWIO_CROP_BOX_READERS = [
  (svg) => katanaDrawioPreferredContentBox(svg),
  (svg) => katanaDrawioMeasuredContentBox(svg),
];
function katanaDrawioMeasuredContentBox(svg) {
  return katanaDrawioUnionBox(
    [katanaDrawioContentBox(svg), katanaDrawioPreferredSourceBox(svg)].filter(Boolean),
  );
}
function katanaDrawioPreferredContentBox(svg) {
  const sourceBox = katanaDrawioSourceBoxWithLeftLabelPadding(katanaDrawioPreferredSourceBox(svg));
  const contentBox = katanaDrawioContentBox(svg);
  if (
    katanaDrawioSourceDisablesPageBounds() &&
    katanaDrawioTextOverflowsSourceBox(svg, sourceBox)
  ) {
    return contentBox;
  }
  return katanaDrawioCanUseSourceContentBox(sourceBox) ? sourceBox : katanaDrawioContentBox(svg);
}
function katanaDrawioSourceBoxWithLeftLabelPadding(box) {
  const padding = katanaDrawioAppliedLeftPadding();
  return box && padding > 0
    ? {
        x: box.x - padding,
        y: box.y,
        width: box.width + padding,
        height: box.height,
      }
    : box;
}
function katanaDrawioPreferredSourceBox(svg) {
  return katanaDrawioUsesDevicePageContentCrop()
    ? katanaDrawioSourcePaintBox(svg)
    : katanaDrawioSourceContentBox(svg);
}
function katanaDrawioTextOverflowsSourceBox(svg, sourceBox) {
  if (!katanaDrawioCanUseSourceContentBox(sourceBox)) {
    return false;
  }
  return katanaDrawioContentElements(svg)
    .filter((element) => element.localName === "text")
    .map(katanaDrawioElementBox)
    .some((box) => katanaDrawioBoxOverflowsSourceBox(box, sourceBox));
}
function katanaDrawioBoxOverflowsSourceBox(box, sourceBox) {
  return [
    box.x < sourceBox.x,
    box.y < sourceBox.y,
    katanaDrawioBoxRight(box) > katanaDrawioBoxRight(sourceBox),
    katanaDrawioBoxBottom(box) > katanaDrawioBoxBottom(sourceBox),
  ].some(Boolean);
}
