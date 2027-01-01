function katanaCanInstallDrawioHtmlTextLabel(group, entry) {
  if (
    entry.forceReplaceExisting &&
    katanaDrawioPreserveExportedHtmlLabel(
      katanaDrawioCellLocalElements(group, "foreignObject")[0],
      entry.label,
    )
  ) {
    return false;
  }
  if (
    entry.replaceExisting &&
    !entry.forceReplaceExisting &&
    katanaDrawioNativeTextContainsEveryLine(group, entry.label)
  ) {
    return false;
  }
  return [entry.replaceExisting, !katanaDrawioGroupHasForeignObject(group)].some(Boolean);
}
const KATANA_DRAWIO_PRESERVED_HTML_LABELS = new WeakSet();
function katanaDrawioPreserveExportedHtmlLabel(foreignObject, label) {
  if (!katanaDrawioHasCompleteExportedHtmlLabel(foreignObject, label)) return false;
  KATANA_DRAWIO_PRESERVED_HTML_LABELS.add(foreignObject);
  return true;
}
function katanaDrawioHasCompleteExportedHtmlLabel(foreignObject, label) {
  const outer = foreignObject?.children[0];
  const box = outer?.children[0];
  const content = box?.children[0];
  if (![outer, box, content].every((node) => node?.localName === "div")) {
    return false;
  }
  const normalized = (value) => String(value ?? "").replace(/\s+/gu, "");
  const expected = normalized(label);
  return expected.length > 0 && normalized(content.textContent) === expected;
}
function katanaDrawioNativeTextContainsEveryLine(group, label) {
  const content = [
    ...katanaDrawioCellLocalElements(group, "foreignObject"),
    ...katanaDrawioCellLocalElements(group, "text"),
  ]
    .map((foreignObject) => String(foreignObject.textContent ?? ""))
    .join(" ");
  let offset = 0;
  return katanaDrawioTextLines(label)
    .map((line) => line.trim())
    .filter(Boolean)
    .every((line) => {
      const index = content.indexOf(line, offset);
      offset = index < 0 ? offset : index + line.length;
      return index >= 0;
    });
}
function katanaDrawioHtmlTextLabelContext(group, entry) {
  return {
    group,
    entry,
    box: katanaDrawioCellShapeBox(group),
    fallback: katanaDrawioTextNodes(group),
  };
}
function katanaHasDrawioHtmlTextLabelContext(context) {
  return [context.box, context.fallback.length > 0].every(Boolean);
}
function katanaApplyDrawioHtmlTextLabel(context) {
  if (context.entry.replaceExisting) {
    katanaRemoveDrawioHtmlTextForeignObjects(context.group);
  }
  const label = katanaCreateDrawioHtmlTextLabel(context.entry, context.box, context.fallback);
  context.group.appendChild(label);
}
function katanaRemoveDrawioHtmlTextForeignObjects(group) {
  katanaDrawioCellLocalElements(group, "foreignObject").forEach(katanaRemoveDrawioNode);
}
function katanaCreateDrawioHtmlTextLabel(entry, box, fallback) {
  const group = katanaCreateDrawioSvgElement("g");
  const switchNode = katanaCreateDrawioSvgElement("switch");
  switchNode.appendChild(katanaCreateDrawioHtmlTextForeignObject(entry, box));
  const normalizedFallback = katanaNormalizedDrawioHtmlTextFallbackNodes(fallback, entry, box);
  normalizedFallback.forEach((node) => {
    switchNode.appendChild(node);
  });
  group.appendChild(switchNode);
  return group;
}
function katanaNormalizedDrawioHtmlTextFallbackNodes(nodes, entry, box) {
  const lines = String(entry.label)
    .split(/\n+/)
    .map((line) => line.trim())
    .filter(Boolean);
  if (lines.length === 0) {
    return nodes;
  }
  return nodes.map((node) => katanaNormalizedDrawioHtmlTextFallbackNode(node, lines, entry, box));
}
function katanaNormalizedDrawioHtmlTextFallbackNode(node, lines, entry, box) {
  if (node.tagName !== "text") {
    return node;
  }
  const tspans = Array.from(node.querySelectorAll("tspan"));
  if (tspans.length === 0) {
    node.replaceChildren(
      ...lines.map((line, index) => katanaDrawioLineBreakTspan(node, line, index)),
    );
    katanaRepositionDrawioHtmlTextFallbackNode(node, entry, box, lines.length);
    return node;
  }
  const mergedLines = lines.slice(0, tspans.length);
  if (lines.length > tspans.length) {
    const head = lines.slice(0, tspans.length - 1);
    const tail = lines.slice(tspans.length - 1).join(" ");
    mergedLines.splice(0, mergedLines.length, ...head, tail);
  }
  tspans.forEach((tspan, index) => {
    tspan.textContent = mergedLines[index] ?? "";
  });
  katanaRepositionDrawioHtmlTextFallbackNode(node, entry, box, mergedLines.length);
  return node;
}
function katanaRepositionDrawioHtmlTextFallbackNode(node, entry, box, lineCount) {
  const y = katanaDrawioHtmlTextFallbackY(entry.style, box, lineCount);
  node.setAttribute("y", String(Math.round(y)));
}
function katanaDrawioHtmlTextFallbackY(style, box, lineCount) {
  const top = katanaDrawioHtmlTextTop(style, box);
  const fontSize = katanaDrawioFontSize(style);
  const alignment = katanaDrawioHtmlTextVerticalAlign(style);
  const height = katanaDrawioHtmlTextHeight(style, box);
  const lineDy = Number(katanaDrawioTextLineDy(1, fontSize));
  const lineOffset = Math.max(0, lineCount - 1) * lineDy;
  if (alignment === "top") {
    return top + fontSize;
  }
  if (alignment === "bottom") {
    return top + height - lineOffset;
  }
  return top + height / 2 + fontSize / 2 - lineOffset / 2;
}
function katanaCreateDrawioHtmlTextForeignObject(entry, box) {
  const foreignObject = katanaCreateDrawioSvgElement("foreignObject");
  foreignObject.setAttribute("style", "overflow: visible; text-align: left;");
  foreignObject.setAttribute("pointer-events", "none");
  foreignObject.setAttribute("width", "100%");
  foreignObject.setAttribute("height", "100%");
  foreignObject.setAttribute(
    "requiredFeatures",
    "http://www.w3.org/TR/SVG11/feature#Extensibility",
  );
  foreignObject.appendChild(katanaCreateDrawioHtmlTextOuterDiv(entry, box));
  return foreignObject;
}
function katanaCreateDrawioHtmlTextOuterDiv(entry, box) {
  const div = katanaCreateDrawioHtmlElement("div");
  div.setAttribute("xmlns", "http://www.w3.org/1999/xhtml");
  div.setAttribute("style", katanaDrawioHtmlTextOuterStyle(entry.style, box));
  div.appendChild(katanaCreateDrawioHtmlTextBoxDiv(entry, box));
  return div;
}
