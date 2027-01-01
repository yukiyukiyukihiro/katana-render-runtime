function katanaChildTextMeasuredBox(node) {
  const childBox = katanaUnionBox(katanaVisibleChildBoxes(node));
  const text = katanaMeasuredNodeText(node, childBox);
  return katanaBox(
    0,
    0,
    katanaMeasuredTextWidth(text, childBox),
    katanaMeasuredTextHeight(text, childBox),
  );
}
function katanaMeasuredNodeText(node, childBox) {
  return katanaOwnText(node) || katanaFallbackLayoutText(node, childBox);
}
function katanaFallbackLayoutText(node, childBox) {
  return childBox.width === 0 ? katanaLayoutTextContent(node) : "";
}
function katanaMeasuredTextWidth(text, childBox) {
  return Math.max(16, katanaTextWidthFallback(text), childBox.width);
}
function katanaMeasuredTextHeight(text, childBox) {
  return Math.max(24, katanaTextHeightFallback(text), childBox.height);
}
function katanaTextWidthFallback(text) {
  return text.length === 0 ? 0 : Math.max(16, katanaTextWidth(text));
}
function katanaTextHeightFallback(text) {
  return text.length === 0 ? 0 : 24;
}
function katanaLineBox(node) {
  if (node.localName !== "line") {
    return null;
  }
  return katanaLineShapeBox(node);
}
function katanaLineShapeBox(node) {
  const x1 = katanaNumberAttrOrDefault(node, "x1", 0);
  const y1 = katanaNumberAttrOrDefault(node, "y1", 0);
  const x2 = katanaNumberAttrOrDefault(node, "x2", 0);
  const y2 = katanaNumberAttrOrDefault(node, "y2", 0);
  return katanaBox(Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1));
}
function katanaCircleBox(node) {
  if (!katanaIsRoundSvgShape(node)) {
    return null;
  }
  return katanaRoundShapeBox(node);
}
function katanaRoundShapeBox(node) {
  const cx = katanaNumberAttrOrDefault(node, "cx", 0);
  const cy = katanaNumberAttrOrDefault(node, "cy", 0);
  const rx = katanaRoundRadius(node, "rx");
  const ry = katanaRoundRadius(node, "ry");
  // ブラウザのSVGLength/RectFは演算前からfloat32なので、最後だけの丸めでは辺がずれる。
  const fx = Math.fround(cx),
    fy = Math.fround(cy),
    frx = Math.fround(rx),
    fry = Math.fround(ry);
  if (
    node.namespaceURI !== "http://www.w3.org/2000/svg" ||
    rx < 0 ||
    ry < 0 ||
    ![fx, fy, frx, fry].every(Number.isFinite)
  )
    return katanaBox(cx - rx, cy - ry, rx * 2, ry * 2);
  return katanaBox(
    Math.fround(fx - frx),
    Math.fround(fy - fry),
    Math.fround(frx * 2),
    Math.fround(fry * 2),
  );
}
function katanaRoundRadius(node, name) {
  return katanaNumberAttr(node, name) ?? katanaNumberAttrOrDefault(node, "r", 0);
}
function katanaIsRoundSvgShape(node) {
  return ["circle", "ellipse"].includes(node.localName);
}
function katanaTransformChildBox(node, box) {
  const transform = katanaTransformValue(node).trim();
  if (!transform) return box;
  const translation = katanaSimpleSvgTranslation(transform);
  if (translation) {
    return katanaBox(box.x + translation[0], box.y + translation[1], box.width, box.height);
  }
  const transformed = katanaTransformSvgBox(transform, box.x, box.y, box.width, box.height);
  if (!transformed) throw new Error("SVG child transform returned no bounds");
  return katanaBox(transformed.x, transformed.y, transformed.width, transformed.height);
}
function katanaTransformValue(node) {
  return String(node?.getAttribute?.("transform") ?? "");
}
