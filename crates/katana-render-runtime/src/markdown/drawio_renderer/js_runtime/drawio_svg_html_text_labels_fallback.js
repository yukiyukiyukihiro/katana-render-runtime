function katanaCreateDrawioHtmlTextBoxDiv(entry, box) {
  const div = katanaCreateDrawioHtmlElement("div");
  div.setAttribute("style", katanaDrawioHtmlTextBoxStyle(entry.style, box));
  div.appendChild(katanaCreateDrawioHtmlTextContentDiv(entry));
  return div;
}
function katanaCreateDrawioHtmlTextContentDiv(entry) {
  const div = katanaCreateDrawioHtmlElement("div");
  div.setAttribute("data-katana-drawio-html-text", "content");
  div.setAttribute("style", katanaDrawioHtmlTextContentStyle(entry.style));
  div.innerHTML = entry.html;
  katanaNormalizeDrawioHtmlTextContentColors(div);
  katanaPreserveDrawioHtmlTextDarkBackgroundColor(div, entry.style);
  return div;
}
function katanaPreserveDrawioHtmlTextDarkBackgroundColor(element, style) {
  const color = katanaDrawioColorKey(katanaDrawioTextColor(style));
  if (katanaDrawioKeepsLightHtmlTextOnDarkBackground(style, color)) {
    element.setAttribute(
      "style",
      katanaDrawioHtmlStyleWithColor(element.getAttribute("style"), "#ffffff"),
    );
  }
}
function katanaNormalizeDrawioHtmlTextContentColors(root) {
  if (!katanaDrawioIsDarkMode()) {
    return;
  }
  katanaDrawioHtmlTextContentDescendants(root)
    .filter((node) => node.getAttribute("style"))
    .forEach((node) => {
      katanaApplyDrawioHtmlTextStyleColor(node);
      katanaApplyDrawioHtmlTextSourceBackground(node);
    });
  katanaDrawioHtmlTextContentDescendants(root)
    .filter((node) => node.getAttribute("color"))
    .forEach(katanaApplyDrawioHtmlTextColorAttribute);
}
function katanaApplyDrawioHtmlTextSourceBackground(element) {
  let style = element.getAttribute("style");
  for (const property of ["background", "background-color"]) {
    const sourceColor = katanaDrawioStylePropertyValue(style, property);
    const darkColor = katanaDrawioOfficialDarkColor(sourceColor);
    if (darkColor) {
      style = katanaDrawioStyleWithProperty(style, property, darkColor);
    }
  }
  element.setAttribute("style", style);
}
function katanaDrawioHtmlTextContentDescendants(root) {
  return Array.from(root.querySelectorAll("*"));
}
function katanaApplyDrawioHtmlTextColorAttribute(element) {
  const color = katanaDrawioHtmlTextExplicitColor(element.getAttribute("color"));
  if (color) {
    element.setAttribute(
      "style",
      katanaDrawioHtmlStyleWithColor(element.getAttribute("style"), color),
    );
    katanaMarkDrawioHtmlTextExplicitColor(element);
  }
}
function katanaApplyDrawioHtmlTextStyleColor(element) {
  const style = element.getAttribute("style");
  const color = katanaDrawioHtmlTextExplicitColor(katanaDrawioStylePropertyValue(style, "color"));
  if (color) {
    element.setAttribute("style", katanaDrawioHtmlStyleWithColor(style, color));
    katanaMarkDrawioHtmlTextExplicitColor(element);
  }
}
function katanaMarkDrawioHtmlTextExplicitColor(element) {
  element.setAttribute("data-katana-drawio-html-text-explicit-color", "1");
}
function katanaDrawioHtmlTextExplicitColor(color) {
  if ([katanaDrawioIsDarkMode(), katanaDrawioHtmlTextIsExplicitWhite(color)].every(Boolean)) {
    return "#121212";
  }
  return [color]
    .filter(Boolean)
    .map((it) => katanaDrawioResolvedTextColor(katanaDrawioColorKey(it)))
    .filter(Boolean)
    .concat([""])[0];
}
function katanaDrawioHtmlTextIsExplicitWhite(color) {
  return ["#fff", "#ffffff", "rgb(255, 255, 255)", "white"].includes(katanaDrawioColorKey(color));
}
function katanaDrawioHtmlStyleWithColor(style, color) {
  const text = String(style ?? "").trim();
  if (katanaDrawioStylePropertyValue(text, "color")) {
    return katanaDrawioStyleWithProperty(text, "color", color);
  }
  return [text, `color: ${color}`].filter(Boolean).join("; ");
}
function katanaCreateDrawioSvgElement(tagName) {
  return document.createElementNS("http://www.w3.org/2000/svg", tagName);
}
function katanaCreateDrawioHtmlElement(tagName) {
  return document.createElementNS("http://www.w3.org/1999/xhtml", tagName);
}
