const KATANA_DRAWIO_NEGATIVE_EDGE_MARKUP_LABEL_X_OFFSET = -40;

function katanaInstallDrawioHtmlTextLabels(svg) {
  katanaDrawioHtmlTextLabelEntries().forEach((entry) => {
    katanaInstallDrawioHtmlTextLabel(svg, entry);
  });
  katanaNormalizeDrawioNativeEdgeHtmlTextLabels(svg);
}

function katanaDrawioHtmlTextLabelEntries() {
  return katanaDrawioSourceLabelEntries()
    .map(katanaDrawioHtmlTextLabelEntry)
    .filter(katanaHasDrawioHtmlTextLabel);
}

function katanaDrawioHtmlTextLabelEntry(entry) {
  const forceReplaceExisting = katanaShouldForceReplaceDrawioHtmlTextLabel(
    entry.value,
    entry.style,
  );
  return {
    id: entry.id,
    html: katanaDrawioHtmlTextLabelHtml(entry.value),
    label: entry.label,
    edge: entry.edge,
    forceReplaceExisting,
    replaceExisting: katanaShouldReplaceDrawioHtmlTextLabel(entry.value, entry.style),
    style: entry.style,
  };
}

function katanaDrawioHtmlTextLabelHtml(html) {
  const normalizedHtml = katanaDrawioHtmlTextNormalizedLabelHtml(html);
  return katanaDrawioIsDarkMode()
    ? normalizedHtml
        .replaceAll('color="#000000"', 'color="#ededed"')
        .replaceAll('color="#ffffff"', 'color="#121212"')
        .replaceAll('color="#FFFFFF"', 'color="#121212"')
    : normalizedHtml;
}

function katanaDrawioHtmlTextNormalizedLabelHtml(html) {
  const normalized = katanaDrawioHtmlTextHasMarkup(html)
    ? katanaTrimDrawioEdgeHtmlTextBreaks(String(html))
    : katanaDrawioEscapedPlainHtmlText(html);
  return normalized.replace(/&nbsp;/gi, " ");
}

function katanaTrimDrawioEdgeHtmlTextBreaks(html) {
  return katanaTrimDrawioTrailingHtmlTextBreaks(katanaTrimDrawioLeadingHtmlTextBreaks(html));
}

function katanaTrimDrawioLeadingHtmlTextBreaks(html) {
  return String(html).replace(
    /^(?:(?:\s|&nbsp;)+|<br(?:\s[^>]*)?\s*\/?>|<div>\s*(?:<br(?:\s[^>]*)?\s*\/?>|&nbsp;)?\s*<\/div>)+/i,
    "",
  );
}

function katanaTrimDrawioTrailingHtmlTextBreaks(html) {
  return String(html).replace(
    /(?:(?:\s|&nbsp;)+|<br(?:\s[^>]*)?\s*\/?>|<div>\s*(?:<br(?:\s[^>]*)?\s*\/?>|&nbsp;)?\s*<\/div>)+$/i,
    "",
  );
}

function katanaDrawioHtmlTextHasMarkup(html) {
  return [!katanaDrawioIsStereotypeLabel(html), /<\/?[a-zA-Z][^>]*>/.test(String(html))].every(
    Boolean,
  );
}

function katanaDrawioEscapedPlainHtmlText(html) {
  return katanaDrawioPlainHtmlTextLines(html).map(katanaDrawioEscapePlainHtmlTextLine).join("<br>");
}

function katanaDrawioPlainHtmlTextLines(html) {
  const lines = String(html).split(/\r?\n/);
  return katanaTrimDrawioEmptyEdgeTextLines(lines);
}

function katanaTrimDrawioEmptyEdgeTextLines(lines) {
  let start = 0;
  let end = lines.length;
  while (start < end && lines[start].trim() === "") {
    start += 1;
  }
  while (end > start && lines[end - 1].trim() === "") {
    end -= 1;
  }
  return lines.slice(start, end);
}

function katanaDrawioEscapePlainHtmlTextLine(line) {
  return String(line).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
}

function katanaShouldReplaceDrawioHtmlTextLabel(html, style) {
  return [
    katanaShouldForceReplaceDrawioHtmlTextLabel(html, style),
    [!katanaDrawioHtmlTextHasMarkup(html), String(html).includes("\n")].every(Boolean),
  ].some(Boolean);
}

function katanaShouldForceReplaceDrawioHtmlTextLabel(_html, style) {
  return katanaDrawioIsFillHtmlTextLabel(style);
}

function katanaHasDrawioHtmlTextLabel(entry) {
  return [entry.id, entry.html, entry.label, katanaShouldInstallDrawioHtmlTextLabel(entry)].every(
    Boolean,
  );
}

function katanaShouldInstallDrawioHtmlTextLabel(entry) {
  if (katanaDrawioShouldKeepNativeEdgeHtmlTextLabel(entry)) {
    return false;
  }
  return [katanaDrawioStyleValue(entry.style, "html") === "1", entry.replaceExisting].some(Boolean);
}

function katanaDrawioShouldKeepNativeEdgeHtmlTextLabel(entry) {
  return [entry.edge, katanaDrawioHtmlTextHasMarkup(entry.html), !entry.replaceExisting].every(
    Boolean,
  );
}

function katanaNormalizeDrawioNativeEdgeHtmlTextLabels(svg) {
  const geometryById = katanaDrawioSourceGeometryById();
  katanaDrawioNativeEdgeHtmlTextLabelEntries()
    .filter((entry) => katanaDrawioShouldShiftNegativeEdgeHtmlTextLabel(entry, geometryById))
    .map((entry) => katanaDrawioCellGroup(svg, entry.id))
    .filter(Boolean)
    .forEach(katanaShiftDrawioNativeEdgeTextLabels);
}

function katanaDrawioSourceGeometryById() {
  return new Map(katanaDrawioSourceGeometryEntries().map((entry) => [entry.id, entry]));
}

function katanaDrawioNativeEdgeHtmlTextLabelEntries() {
  return katanaDrawioSourceLabelEntries()
    .map(katanaDrawioHtmlTextLabelEntry)
    .filter(katanaHasDrawioNativeEdgeHtmlTextLabel);
}

function katanaHasDrawioNativeEdgeHtmlTextLabel(entry) {
  return [entry.id, entry.html, entry.label].every(Boolean);
}

function katanaDrawioShouldShiftNegativeEdgeHtmlTextLabel(entry, geometryById) {
  return [
    katanaDrawioShouldKeepNativeEdgeHtmlTextLabel(entry),
    geometryById.get(entry.id)?.x < 0,
  ].every(Boolean);
}

function katanaShiftDrawioNativeEdgeTextLabels(group) {
  Array.from(group.childNodes)
    .filter((node) => node.localName === "text")
    .forEach((node) => {
      node.setAttribute(
        "transform",
        `translate(${KATANA_DRAWIO_NEGATIVE_EDGE_MARKUP_LABEL_X_OFFSET},0)`,
      );
    });
}

function katanaInstallDrawioHtmlTextLabel(svg, entry) {
  [katanaDrawioCellGroup(svg, entry.id)]
    .filter(Boolean)
    .filter((group) => katanaCanInstallDrawioHtmlTextLabel(group, entry))
    .map((group) => katanaDrawioHtmlTextLabelContext(group, entry))
    .filter(katanaHasDrawioHtmlTextLabelContext)
    .forEach(katanaApplyDrawioHtmlTextLabel);
}
