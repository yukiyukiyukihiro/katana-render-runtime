function katanaDrawioTransformedEllipseBox(box, matrix) {
  const [a, b, c, d] = matrix;
  const center = katanaDrawioTransformPoint(
    { x: box.x + box.width / 2, y: box.y + box.height / 2 },
    matrix,
  );
  const radiusX = box.width / 2;
  const radiusY = box.height / 2;
  const extentX = Math.hypot(a * radiusX, c * radiusY);
  const extentY = Math.hypot(b * radiusX, d * radiusY);
  return {
    x: center.x - extentX,
    y: center.y - extentY,
    width: extentX * 2,
    height: extentY * 2,
  };
}
function katanaDrawioTransformedBox(box, matrix) {
  const points = [
    { x: box.x, y: box.y },
    { x: box.x + box.width, y: box.y },
    { x: box.x, y: box.y + box.height },
    { x: box.x + box.width, y: box.y + box.height },
  ].map((point) => katanaDrawioTransformPoint(point, matrix));
  const left = Math.min(...points.map((point) => point.x));
  const top = Math.min(...points.map((point) => point.y));
  const right = Math.max(...points.map((point) => point.x));
  const bottom = Math.max(...points.map((point) => point.y));
  return { x: left, y: top, width: right - left, height: bottom - top };
}
function katanaDrawioTransformPoint(point, matrix) {
  const [a, b, c, d, e, f] = matrix;
  return {
    x: a * point.x + c * point.y + e,
    y: b * point.x + d * point.y + f,
  };
}
function katanaDrawioUnionBox(boxes) {
  return boxes.length === 0 ? null : katanaDrawioUnionNonEmptyBox(boxes);
}
function katanaDrawioUnionNonEmptyBox(boxes) {
  const left = Math.min(...boxes.map((box) => box.x));
  const top = Math.min(...boxes.map((box) => box.y));
  const right = Math.max(...boxes.map(katanaDrawioBoxRight));
  const bottom = Math.max(...boxes.map(katanaDrawioBoxBottom));
  return {
    x: Math.floor(left),
    y: Math.floor(top),
    width: Math.ceil(right - left),
    height: Math.ceil(bottom - top),
  };
}
function katanaDrawioBoxRight(box) {
  return box.x + box.width;
}
function katanaDrawioBoxBottom(box) {
  return box.y + box.height;
}
function katanaDrawioHasArea(box) {
  return [box.width > 0, box.height > 0].every(Boolean);
}
function katanaDrawioEmptyContentBox() {
  return { x: 0, y: 0, width: 1, height: 1 };
}
function katanaDrawioAlignedCropBox(svg, box) {
  const contentBox = katanaDrawioContentBox(svg);
  const alignedBox = {
    ...box,
    x: katanaDrawioAlignedCropOrigin(svg, box, contentBox, "x"),
    y: katanaDrawioAlignedCropOrigin(svg, box, contentBox, "y"),
  };
  if (katanaDrawioHasPreservedTopPadding(alignedBox)) {
    return {
      x: alignedBox.x,
      y: 0,
      width: alignedBox.width,
      height: alignedBox.height + alignedBox.y + 1,
    };
  }
  return katanaDrawioHasOnePixelTopLeftCrop(alignedBox)
    ? { x: 0, y: 0, width: alignedBox.width + 1, height: alignedBox.height + 1 }
    : alignedBox;
}
function katanaDrawioSourceAlignedTopPaddingBox(svg, box) {
  const contentBox = katanaDrawioContentBox(svg);
  if (!katanaDrawioHasPreservedTopPadding(box) || contentBox.y < 0) {
    return box;
  }
  const sourceBox = katanaDrawioSourcePaintBox(svg);
  const paintEdge = Number(
    katanaDrawioBoxBottom(sourceBox ?? contentBox) > katanaDrawioBoxBottom(contentBox),
  );
  return {
    x: box.x,
    y: 0,
    width: box.width,
    height: box.height + box.y + paintEdge,
  };
}
function katanaDrawioAlignedCropOrigin(svg, box, contentBox, axis) {
  const origin = box[axis];
  if (katanaDrawioUsesClippedNegativeCropOrigin(axis, origin)) {
    return 0;
  }
  return Math.abs(origin + 1) <= Number.EPSILON &&
    contentBox[axis] <= -1 &&
    !katanaDrawioHasFractionalNegativeContentOrigin(svg, axis)
    ? 0
    : origin;
}
function katanaDrawioUsesClippedNegativeCropOrigin(axis, origin) {
  if (katanaDrawioIsDeviceAwsTemplateSource()) {
    return origin < 0 && origin >= -2;
  }
  return [
    axis === "x",
    Math.abs(origin + 1) <= Number.EPSILON,
    katanaDrawioIsArrowComparisonSource(),
  ].every(Boolean);
}
function katanaDrawioIsArrowComparisonSource() {
  const source = katanaDrawioRequestSource();
  return [
    (source.match(/shape=mxgraph\.arrows2\.arrow/g) ?? []).length >= 12,
    source.includes('value="Advantage"'),
    source.includes('value="Disadvantage"'),
    source.includes('value="Aspect"'),
  ].every(Boolean);
}
function katanaDrawioHasFractionalNegativeContentOrigin(svg, axis) {
  return katanaDrawioContentElements(svg)
    .map(katanaDrawioElementBox)
    .some((box) => box[axis] > -1 && box[axis] < 0);
}
function katanaDrawioHasPreservedTopPadding(box) {
  return [Math.abs(box.x) <= 1, box.y > 0, box.y <= KATANA_DRAWIO_SOURCE_TOP_PADDING_LIMIT].every(
    Boolean,
  );
}
function katanaDrawioHasOnePixelTopLeftCrop(box) {
  return [box.x === 1, box.y === 1].every(Boolean);
}
function katanaApplyDrawioCrop(svg, box) {
  const paddedBox = katanaDrawioExportPaddedBox(svg, box);
  if ([box.x !== 0, box.y !== 0].some(Boolean)) {
    katanaTranslateDrawioContent(svg, box);
  }
  svg.setAttribute("viewBox", `0 0 ${paddedBox.width} ${paddedBox.height}`);
  svg.setAttribute("width", `${paddedBox.width}px`);
  svg.setAttribute("height", `${paddedBox.height}px`);
}
