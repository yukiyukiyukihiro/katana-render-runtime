function katanaDrawioLargeWhitePathColor(element, name, value) {
  if (!katanaDrawioIsLargeWhitePath(element, name, value)) {
    return "";
  }
  return "#121212";
}
function katanaDrawioOpaqueBlackPathColor(element, name, value) {
  if (!katanaDrawioIsOpaqueBlackPath(element, name, value)) {
    return "";
  }
  return "#ffffff";
}
function katanaDrawioIsOpaqueBlackPath(element, name, value) {
  return [
    katanaDrawioIsDarkMode(),
    element.localName === "path",
    katanaDrawioUsesOfficialWhiteBlackPath(element),
    ["fill", "stroke"].includes(name),
    value === "#000000",
    katanaDrawioPaintOpacity(element, name) >= 1,
  ].every(Boolean);
}
function katanaDrawioUsesOfficialWhiteBlackPath(element) {
  return [
    katanaDrawioElementCellIsEdge(element),
    katanaDrawioElementCellHasStyleKey(element, "swimlane"),
  ].some(Boolean);
}
function katanaDrawioPaintOpacity(element, name) {
  const value =
    element.getAttribute(`${name}-opacity`) ||
    katanaDrawioStylePropertyValue(katanaDrawioElementStyleText(element), `${name}-opacity`) ||
    element.getAttribute("opacity") ||
    "1";
  return Number.parseFloat(value);
}
function katanaDrawioIsLargeWhitePath(element, name, value) {
  return [
    katanaDrawioIsDarkMode(),
    element.localName === "path",
    name === "fill",
    value === "#ffffff",
    katanaDrawioElementArea(element) > KATANA_DRAWIO_LARGE_WHITE_PATH_AREA,
  ].every(Boolean);
}
function katanaDrawioElementArea(element) {
  const box = element.getBBox();
  return box.width * box.height;
}
function katanaDrawioIsPaintAttribute(name) {
  return KATANA_DRAWIO_PAINT_ATTRIBUTES.has(name);
}
function katanaDrawioIsVisualShapeTag(element) {
  return KATANA_DRAWIO_VISUAL_SHAPE_TAGS.has(element.localName);
}
function katanaDrawioIsAzureShapeElement(element) {
  return KATANA_DRAWIO_AZURE_SHAPE_PREFIXES.some((it) =>
    katanaDrawioElementCellShape(element).startsWith(it),
  );
}
function katanaDrawioIsLegacyAwsShapeElement(element) {
  return ["mxgraph.aws.", "mxgraph.aws3.", "mxgraph.aws4."].some((it) =>
    katanaDrawioElementCellShape(element).startsWith(it),
  );
}
const KATANA_DRAWIO_AWS_LEGACY_DARK_COLOR = new Map([
  ["fill|#000000", "#ededed"],
  ["fill|#2e73b8", "#5f9bd6"],
  ["fill|#7d7c7c", "#848383"],
  ["fill|#d2d3d3", "#373838"],
  ["fill|#d9a741", "#835801"],
  ["fill|#e05243", "#ef7568"],
  ["fill|#f58534", "#bd5c17"],
  ["fill|#f58536", "#bd5c18"],
  ["fill|#ffffff", "#232f3e"],
  ["stroke|#000000", "#ffffff"],
  ["stroke|#e6e6e6", "#272727"],
]);
const KATANA_DRAWIO_AZURE_DARK_COLOR = new Map([
  ["color|#ffffff", "#121212"],
  ["color|rgb(255, 255, 255)", "rgb(18, 18, 18)"],
  ["fill|#ffffff", "#121212"],
  ["fill|rgb(255, 255, 255)", "rgb(18, 18, 18)"],
  ["stroke|#ffffff", "#121212"],
  ["stroke|rgb(255, 255, 255)", "rgb(18, 18, 18)"],
]);
const KATANA_DRAWIO_SOURCE_BLACK_COLORS = new Set(["#000000", "black", "rgb(0, 0, 0)"]);
