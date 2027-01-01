const KATANA_DRAWIO_HTML_TEXT_TOP_PADDING = 8;
const KATANA_DRAWIO_HTML_TEXT_BOTTOM_PADDING = 3;
const KATANA_DRAWIO_HTML_TEXT_LEFT_PADDING = 1;
const KATANA_DRAWIO_HTML_TEXT_TOP_BY_ALIGNMENT = new Map([
  ["top", katanaDrawioTopHtmlTextTop],
  ["middle", katanaDrawioMiddleHtmlTextTop],
  ["bottom", katanaDrawioBottomHtmlTextTop],
]);
const KATANA_DRAWIO_HTML_TEXT_ALIGN_ITEMS = new Map([
  ["top", "flex-start"],
  ["middle", "center"],
  ["bottom", "flex-end"],
]);
const KATANA_DRAWIO_HTML_TEXT_JUSTIFY_CONTENT = new Map([
  ["left", "flex-start"],
  ["center", "center"],
  ["right", "flex-end"],
]);
const KATANA_DRAWIO_HTML_TEXT_DARK_COLOR = new Map([
  ["#000000", "light-dark(#000000, #ffffff)"],
  ["default", "light-dark(#000000, #ffffff)"],
]);
const KATANA_DRAWIO_HTML_TEXT_LIGHT_ON_DARK_BACKGROUND = new Set(["#000000", "#ffffff", "default"]);
