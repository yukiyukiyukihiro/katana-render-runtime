const KATANA_DRAWIO_LARGE_WHITE_PATH_AREA = 10000;
const KATANA_DRAWIO_ANDROID_DEVICE_SCREEN_PATH_AREA = 10000;
const KATANA_DRAWIO_AZURE_SHAPE_PREFIXES = ["mxgraph.azure.", "mxgraph.mscae.", "mxgraph.office."];
const KATANA_DRAWIO_VISUAL_SHAPE_TAGS = new Set([
  "circle",
  "ellipse",
  "line",
  "path",
  "polygon",
  "polyline",
  "rect",
]);
const KATANA_DRAWIO_PAINT_ATTRIBUTES = new Set(["fill", "stroke", "stop-color"]);
const KATANA_DRAWIO_AZURE_DARK_ATTRIBUTES = new Set(["color", "fill", "stroke"]);
const KATANA_DRAWIO_ANDROID_DEVICE_SHAPES = new Set([
  "mxgraph.android.phone2",
  "mxgraph.android.tab2",
]);
const KATANA_DRAWIO_ANDROID_DEVICE_SCREEN_COLORS = new Set([
  "#ededed",
  "#202020",
  "rgb(237, 237, 237)",
  "rgb(32, 32, 32)",
]);

function katanaNormalizeDrawioAndroidDeviceScreens(svg) {
  Array.from(svg.querySelectorAll("path"))
    .filter((path) =>
      katanaDrawioIsAndroidDeviceScreenFill(
        path,
        "fill",
        katanaDrawioColorKey(path.getAttribute("fill")),
      ),
    )
    .forEach((path) => {
      path.setAttribute("fill", "transparent");
    });
}

function katanaDrawioContextOriginalColor(element, name, value) {
  return (
    katanaDrawioAzureDocumentDarkColor(element, name, value) ||
    katanaDrawioAzureDarkColor(element, name, value) ||
    katanaDrawioLegacyAwsDarkColor(element, name, value) ||
    katanaDrawioPidWhiteFillColor(element, name, value) ||
    katanaDrawioSimpleDiagramDarkColor(element, name, value) ||
    katanaDrawioFloorplanBlackPaintColor(element, name, value) ||
    katanaDrawioExplicitBlackShapeStrokeColor(element, name, value) ||
    katanaDrawioOpaqueBlackPathColor(element, name, value) ||
    katanaDrawioLargeWhitePathColor(element, name, value)
  );
}

function katanaDrawioExplicitBlackShapeStrokeColor(element, name, value) {
  return katanaDrawioIsExplicitBlackShapeStroke(element, name, value) ? "#ededed" : "";
}

function katanaDrawioIsExplicitBlackShapeStroke(element, name, value) {
  return [
    katanaDrawioIsDarkMode(),
    name === "stroke",
    KATANA_DRAWIO_SOURCE_BLACK_COLORS.has(value),
    KATANA_DRAWIO_SOURCE_BLACK_COLORS.has(
      katanaDrawioColorKey(katanaDrawioElementCellStyleValue(element, "strokeColor")),
    ),
    !katanaDrawioElementCellIsEdge(element),
    katanaDrawioIsVisualShapeTag(element),
  ].every(Boolean);
}

function katanaDrawioFloorplanBlackPaintColor(element, name, value) {
  return [
    katanaDrawioIsDarkMode(),
    ["fill", "stroke"].includes(name),
    value === "#000000",
    katanaDrawioElementCellShape(element).startsWith("mxgraph.floorplan."),
  ].every(Boolean)
    ? "#ebebeb"
    : "";
}

function katanaDrawioPidWhiteFillColor(element, name, value) {
  return katanaDrawioIsPidWhiteFill(element, name, value) ? "#121212" : "";
}

function katanaDrawioIsPidWhiteFill(element, name, value) {
  return [
    katanaDrawioIsDarkMode(),
    name === "fill",
    value === "white",
    ["ellipse", "path"].includes(element.localName),
    katanaDrawioElementHasWhiteSourceFill(element),
    katanaDrawioIsPidWhiteFillSourceElement(element),
  ].every(Boolean);
}

function katanaDrawioElementHasWhiteSourceFill(element) {
  return ["#ffffff", "white"].includes(
    katanaDrawioColorKey(katanaDrawioElementCellStyleValue(element, "fillColor")),
  );
}

function katanaDrawioIsPidWhiteFillSourceElement(element) {
  const shape = katanaDrawioElementCellShape(element);
  const style = katanaDrawioSourceStyleForElement(element);
  return [shape.startsWith("mxgraph.pid."), style.has("ellipse")].some(Boolean);
}

function katanaDrawioIsAndroidDeviceScreenFill(element, name, value) {
  return [
    katanaDrawioIsDarkMode(),
    element.localName === "path",
    name === "fill",
    KATANA_DRAWIO_ANDROID_DEVICE_SCREEN_COLORS.has(value),
    katanaDrawioHasAndroidDeviceSource(),
    katanaDrawioPathDataArea(element) > KATANA_DRAWIO_ANDROID_DEVICE_SCREEN_PATH_AREA,
  ].every(Boolean);
}

function katanaDrawioHasAndroidDeviceSource() {
  const source = katanaDrawioRequestSource();
  return Array.from(KATANA_DRAWIO_ANDROID_DEVICE_SHAPES).some((shape) => source.includes(shape));
}

function katanaDrawioPathDataArea(element) {
  const coordinates = Array.from(String(element.getAttribute("d") ?? "").matchAll(/-?\d+\.?\d*/g))
    .map((match) => Number(match[0]))
    .filter(Number.isFinite);
  if (coordinates.length < 8) {
    return 0;
  }
  const axisCoordinates = (offset) =>
    coordinates.filter((_coordinate, index) => index % 2 === offset);
  return (
    katanaDrawioCoordinateSpan(axisCoordinates(0)) * katanaDrawioCoordinateSpan(axisCoordinates(1))
  );
}

function katanaDrawioCoordinateSpan(coordinates) {
  return Math.max(...coordinates) - Math.min(...coordinates);
}

function katanaDrawioAzureDarkColor(element, name, value) {
  return (
    KATANA_DRAWIO_AZURE_DARK_COLOR.get(katanaDrawioAzureDarkColorKey(element, name, value)) ?? ""
  );
}

function katanaDrawioAzureDarkColorKey(element, name, value) {
  return [
    katanaDrawioIsDarkMode(),
    KATANA_DRAWIO_AZURE_DARK_ATTRIBUTES.has(name),
    katanaDrawioIsAzureShapeElement(element),
  ].every(Boolean)
    ? `${name}|${value}`
    : "";
}

function katanaDrawioLegacyAwsDarkColor(element, name, value) {
  return (
    KATANA_DRAWIO_AWS_LEGACY_DARK_COLOR.get(
      katanaDrawioLegacyAwsDarkColorKey(element, name, value),
    ) ?? ""
  );
}

function katanaDrawioLegacyAwsDarkColorKey(element, name, value) {
  return katanaDrawioShouldMapLegacyAwsDarkColor(element, name) ? `${name}|${value}` : "";
}

function katanaDrawioShouldMapLegacyAwsDarkColor(element, name) {
  return [
    katanaDrawioIsDarkMode(),
    katanaDrawioIsPaintAttribute(name),
    katanaDrawioIsVisualShapeTag(element),
    katanaDrawioIsLegacyAwsShapeElement(element),
  ].every(Boolean);
}
