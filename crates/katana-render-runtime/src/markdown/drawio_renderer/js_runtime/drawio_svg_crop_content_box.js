function katanaDrawioCanUseSourceContentBox(box) {
  return [
    box,
    Number.isFinite(box?.x),
    Number.isFinite(box?.y),
    box?.width > 0,
    box?.height > 0,
  ].every(Boolean);
}
function katanaDrawioShouldMeasureRenderedContent(svg) {
  return [
    katanaDrawioRequestSource().includes("mxgraph.aws3d."),
    katanaDrawioIsAwsSaasSource(),
    katanaDrawioRequestSource().includes("mxgraph.aws"),
    katanaDrawioNeedsMeasuredContentBox(svg),
  ].some(Boolean);
}
function katanaDrawioNeedsMeasuredContentBox(svg) {
  if (!katanaDrawioSourceIsDeviceTemplate()) {
    return false;
  }
  const sourceBox = katanaDrawioSourceContentBox(svg);
  const contentBox = katanaDrawioContentBox(svg);
  if (!sourceBox) {
    return true;
  }
  return [
    sourceBox,
    contentBox,
    sourceBox.width > 0,
    contentBox.width > 0,
    [contentBox.width > sourceBox.width * 1.03, contentBox.height > sourceBox.height * 1.03].some(
      Boolean,
    ),
  ].every(Boolean);
}
function katanaDrawioContentBox(svg) {
  return katanaDrawioOptionalContentBox(svg) ?? katanaDrawioEmptyContentBox();
}
function katanaDrawioOptionalContentBox(svg) {
  const boxes = katanaDrawioContentElements(svg).map(katanaDrawioElementBox);
  return katanaDrawioUnionBox(boxes.filter(katanaDrawioHasArea));
}
function katanaDrawioContentElements(svg) {
  return katanaDrawioContentTagNames()
    .flatMap((tagName) => Array.from(svg.querySelectorAll(tagName)))
    .filter((element) => !katanaShouldIgnoreDrawioContentElement(element));
}
function katanaDrawioContentTagNames() {
  return ["rect", "path", "ellipse", "circle", "line", "polygon", "polyline", "image", "text"];
}
function katanaShouldIgnoreDrawioContentElement(element) {
  return [
    katanaIsWrappedDrawioHtmlFallbackText(element),
    katanaDrawioElementAncestors(element).some((ancestor) => ancestor.localName === "defs"),
  ].some(Boolean);
}
function katanaIsWrappedDrawioHtmlFallbackText(element) {
  const style = katanaDrawioSourceStyleForElement(element);
  return [
    element.localName === "text",
    style.get("whiteSpace") === "wrap",
    Boolean(katanaDrawioContentCellGroup(element)?.querySelector("foreignObject")),
  ].every(Boolean);
}
function katanaDrawioContentCellGroup(element) {
  return katanaDrawioElementAncestors(element)
    .filter((node) => node.getAttribute?.("data-cell-id"))
    .concat([null])[0];
}
function katanaDrawioElementBox(element) {
  const box = element.getBBox();
  const matrix = katanaDrawioElementTransformMatrix(element);
  return ["ellipse", "circle"].includes(element.localName)
    ? katanaDrawioTransformedEllipseBox(box, matrix)
    : katanaDrawioTransformedBox(box, matrix);
}
function katanaDrawioElementTransformMatrix(element) {
  let matrix = katanaDrawioIdentityMatrix();
  let node = element;
  while (node && node !== element.ownerSVGElement) {
    matrix = katanaDrawioMultiplyMatrices(katanaDrawioNodeTransformMatrix(node), matrix);
    node = node.parentNode;
  }
  return matrix;
}
function katanaDrawioNodeTransformMatrix(node) {
  const transform = String(node?.getAttribute?.("transform") ?? "");
  const matches = Array.from(transform.matchAll(/([a-zA-Z]+)\s*\(([^)]*)\)/g));
  return matches.reduce((matrix, match) => {
    return katanaDrawioMultiplyMatrices(matrix, katanaDrawioTransformMatrix(match));
  }, katanaDrawioIdentityMatrix());
}
function katanaDrawioTransformMatrix(match) {
  const name = match[1].toLowerCase();
  const values = katanaDrawioTransformNumbers(match[2]);
  if (name === "matrix" && values.length >= 6) {
    return values.slice(0, 6);
  }
  if (name === "translate") {
    return [1, 0, 0, 1, values[0] ?? 0, values[1] ?? 0];
  }
  if (name === "scale") {
    const x = values[0] ?? 1;
    return [x, 0, 0, values[1] ?? x, 0, 0];
  }
  if (name === "rotate") {
    return katanaDrawioRotateMatrix(values);
  }
  if (name === "skewx") {
    return [1, 0, Math.tan(katanaDrawioRadians(values[0] ?? 0)), 1, 0, 0];
  }
  if (name === "skewy") {
    return [1, Math.tan(katanaDrawioRadians(values[0] ?? 0)), 0, 1, 0, 0];
  }
  return katanaDrawioIdentityMatrix();
}
function katanaDrawioTransformNumbers(value) {
  return Array.from(String(value).matchAll(/[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?/gi), (match) =>
    Number(match[0]),
  );
}
function katanaDrawioRotateMatrix(values) {
  const angle = katanaDrawioRadians(values[0] ?? 0);
  const cosine = Math.cos(angle);
  const sine = Math.sin(angle);
  const rotation = [cosine, sine, -sine, cosine, 0, 0];
  if (values.length < 3) {
    return rotation;
  }
  const center = [1, 0, 0, 1, values[1], values[2]];
  const inverseCenter = [1, 0, 0, 1, -values[1], -values[2]];
  return katanaDrawioMultiplyMatrices(
    katanaDrawioMultiplyMatrices(center, rotation),
    inverseCenter,
  );
}
function katanaDrawioRadians(degrees) {
  return (degrees * Math.PI) / 180;
}
function katanaDrawioIdentityMatrix() {
  return [1, 0, 0, 1, 0, 0];
}
function katanaDrawioMultiplyMatrices(left, right) {
  const [a1, b1, c1, d1, e1, f1] = left;
  const [a2, b2, c2, d2, e2, f2] = right;
  return [
    a1 * a2 + c1 * b2,
    b1 * a2 + d1 * b2,
    a1 * c2 + c1 * d2,
    b1 * c2 + d1 * d2,
    a1 * e2 + c1 * f2 + e1,
    b1 * e2 + d1 * f2 + f1,
  ];
}
