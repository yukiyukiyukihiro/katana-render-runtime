function katanaIsNativeTextOwnerDirectionSafe(node) {
  for (let current = node; current; current = current.parentNode) {
    const direction = String(
      current.style?.getPropertyValue?.("direction") ||
        katanaCssComputedStyleValue(current, "direction") ||
        current.getAttribute?.("direction") ||
        "",
    )
      .trim()
      .toLowerCase();
    if (direction && direction !== "ltr") return false;
    const unicodeBidi = String(
      current.style?.getPropertyValue?.("unicode-bidi") ||
        katanaCssComputedStyleValue(current, "unicode-bidi") ||
        current.getAttribute?.("unicode-bidi") ||
        "",
    )
      .trim()
      .toLowerCase();
    if (unicodeBidi && unicodeBidi !== "normal") return false;
  }
  return true;
}
function katanaFallbackTextFragment(fragment, font) {
  const text = fragment.texts.join("");
  return katanaMeasuredTextRun(fragment.node, text, font);
}
function katanaAppendMeasuredTextRun(run, font, state) {
  state.current.text += run.text;
  state.current.parts.push({ ...run, font, x: state.x, y: state.y });
  state.x += katanaRunLayoutAdvance(run);
}
function katanaPositionedTextLineBox(line) {
  const end = line.parts.at(-1);
  const advance = end.x + katanaRunLayoutAdvance(end) - line.x;
  const left = katanaAnchoredTextLeft(line.anchor, line.x, advance);
  return katanaUnionBox(line.parts.map((run) => katanaPositionedTextRunBox(run, left - line.x)));
}
function katanaPositionedTextRunBox(run, offset) {
  if (run.svgMetrics) return katanaSvgRawPositionedRunCell(run, offset);
  const height =
    katanaExplicitHtmlLineHeight(run.node, run.font.size) ??
    katanaBrowserTextBoxHeight(run.font.size);
  const baselineOffset =
    run.node?.namespaceURI === "http://www.w3.org/2000/svg"
      ? katanaSvgDominantBaselineOffset(run.font)
      : 0;
  return katanaBox(
    run.x + offset,
    run.y + baselineOffset - height * katanaTextBoxBaselineRatio(),
    Math.max(1, run.width),
    height,
  );
}
function katanaMeasuredTextRun(node, text, font) {
  const svgMetrics = katanaNativeSvgRunMetrics(node, text, font);
  return svgMetrics !== null
    ? { node, text, width: svgMetrics.advance, svgMetrics }
    : { node, text, width: katanaTextNodeWidth(node, text, font) };
}
