function katanaDrawioShouldResolveTextColor(element, name) {
  return [element.localName === "text", name === "fill"].every(Boolean);
}
function katanaDrawioResolvedColor(element, name, color) {
  return (
    katanaDrawioPaintServerPassthrough(color) ||
    katanaDrawioResolvedNonPaintColor(element, name, color)
  );
}
function katanaDrawioPaintServerPassthrough(color) {
  return katanaDrawioIsPaintServer(color) ? color : "";
}
function katanaDrawioResolvedNonPaintColor(element, name, color) {
  const value = katanaDrawioColorKey(color);
  return (
    katanaDrawioSystemColor(value) ||
    katanaDrawioStencilPlaceholderColor(element, name, value) ||
    katanaDrawioShapeMappedColor(element, name, value) ||
    katanaDrawioContextMappedColor(element, name, value) ||
    katanaDrawioLightDarkExactColor(value) ||
    katanaDrawioThemeMappedColor(element, name, value)
  );
}
function katanaDrawioSystemColor(value) {
  return value === "accentcolor" ? "rgb(0, 117, 255)" : "";
}
function katanaDrawioLightDarkExactColor(value) {
  const colors = KATANA_DRAWIO_LIGHT_DARK_COLORS.get(value);
  return colors?.[Number(katanaDrawioIsDarkMode())] ?? "";
}
function katanaDrawioThemeMappedColor(element, name, value) {
  return (
    katanaDrawioColorMapForTheme().get(value) ||
    katanaDrawioFallbackThemeColor(element, name, value) ||
    value
  );
}
function katanaDrawioContextMappedColor(element, name, value) {
  return [
    katanaDrawioContextOriginalColor(element, name, value),
    katanaDrawioContextColorMapForTheme().get(katanaDrawioContextColorKey(element, name, value)),
  ]
    .filter(Boolean)
    .concat([""])[0];
}
function katanaDrawioShapeMappedColor(element, name, value) {
  return [katanaDrawioShapeColorMap(element).get(`${name}|${value}`)]
    .filter(Boolean)
    .concat([""])[0];
}
function katanaDrawioShapeColorMap(element) {
  return KATANA_DRAWIO_SHAPE_COLOR_MAPS[Number(katanaDrawioIsAws3dElement(element))];
}
function katanaDrawioIsAws3dElement(element) {
  return [
    katanaDrawioIsDarkMode(),
    katanaDrawioElementCellShape(element).startsWith("mxgraph.aws3d."),
  ].every(Boolean);
}
function katanaDrawioColorMapForTheme() {
  return KATANA_DRAWIO_COLOR_BY_THEME[Number(katanaDrawioIsDarkMode())];
}
function katanaDrawioContextColorMapForTheme() {
  return KATANA_DRAWIO_CONTEXT_COLOR_BY_THEME[Number(katanaDrawioIsDarkMode())];
}
function katanaDrawioColorKey(color) {
  return String(color).trim().toLowerCase();
}
function katanaDrawioContextColorKey(element, name, value) {
  return [element.tagName, name, value].map(katanaDrawioColorKey).join("|");
}
function katanaDrawioIsDarkMode() {
  return globalThis.__katanaDrawioRequest?.dark_mode === true;
}
const KATANA_DRAWIO_LIGHT_DARK_COLORS = new Map([
  ["light-dark(#000000, #ffffff)", ["#000000", "#ffffff"]],
  ["light-dark(rgb(255, 255, 255), rgb(18, 18, 18))", ["rgb(255, 255, 255)", "rgb(18, 18, 18)"]],
  ["light-dark(rgb(218, 232, 252), rgb(29, 41, 59))", ["rgb(218, 232, 252)", "rgb(29, 41, 59)"]],
  [
    "light-dark(rgb(108, 142, 191), rgb(92, 121, 163))",
    ["rgb(108, 142, 191)", "rgb(92, 121, 163)"],
  ],
  ["light-dark(rgb(213, 232, 212), rgb(31, 47, 30))", ["rgb(213, 232, 212)", "rgb(31, 47, 30)"]],
  ["light-dark(rgb(130, 179, 102), rgb(68, 110, 44))", ["rgb(130, 179, 102)", "rgb(68, 110, 44)"]],
  ["light-dark(rgb(255, 242, 204), rgb(40, 29, 0))", ["rgb(255, 242, 204)", "rgb(40, 29, 0)"]],
  ["light-dark(rgb(214, 182, 86), rgb(109, 81, 0))", ["rgb(214, 182, 86)", "rgb(109, 81, 0)"]],
  ["light-dark(rgb(248, 206, 204), rgb(81, 45, 43))", ["rgb(248, 206, 204)", "rgb(81, 45, 43)"]],
  ["light-dark(rgb(184, 84, 80), rgb(215, 129, 126))", ["rgb(184, 84, 80)", "rgb(215, 129, 126)"]],
  ["light-dark(rgb(225, 213, 231), rgb(57, 47, 63))", ["rgb(225, 213, 231)", "rgb(57, 47, 63)"]],
  [
    "light-dark(rgb(150, 115, 166), rgb(149, 119, 163))",
    ["rgb(150, 115, 166)", "rgb(149, 119, 163)"],
  ],
  ["light-dark(rgb(255, 230, 204), rgb(54, 33, 10))", ["rgb(255, 230, 204)", "rgb(54, 33, 10)"]],
  ["light-dark(rgb(215, 155, 0), rgb(153, 101, 0))", ["rgb(215, 155, 0)", "rgb(153, 101, 0)"]],
]);
