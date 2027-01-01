/* WHY: CSS Fonts の相対weight表を親の値へ適用し、子の指定で親runのweightを変えない。 */
function katanaRelativeBolderWeight(inherited) {
  if (inherited < KATANA_RELATIVE_FONT_WEIGHT_BOUNDARIES.normal)
    return KATANA_TEXT_FONT_WEIGHTS.normal;
  if (inherited < KATANA_RELATIVE_FONT_WEIGHT_BOUNDARIES.bold) return KATANA_TEXT_FONT_WEIGHTS.bold;
  return Math.max(KATANA_TEXT_FONT_WEIGHTS.heavy, inherited);
}
function katanaRelativeLighterWeight(inherited) {
  if (inherited < KATANA_TEXT_FONT_WEIGHTS.thin) return inherited;
  if (inherited < KATANA_RELATIVE_FONT_WEIGHT_BOUNDARIES.bold) return KATANA_TEXT_FONT_WEIGHTS.thin;
  return inherited < KATANA_RELATIVE_FONT_WEIGHT_BOUNDARIES.heavy
    ? KATANA_TEXT_FONT_WEIGHTS.normal
    : KATANA_TEXT_FONT_WEIGHTS.bold;
}
function katanaResolvedNodeTextFont(node) {
  const context = katanaTextFontContext(node);
  return katanaResolveTextFont(node, context.inherited, context.css);
}
function katanaResolvedNodeTextFontSize(node) {
  if (!node) return KATANA_DEFAULT_TEXT_FONT.size;
  const css = katanaCssText(node);
  const ancestors = [];
  for (let parent = node.parentNode; parent; parent = parent.parentNode) {
    ancestors.push(parent);
  }
  const inherited = ancestors
    .reverse()
    .reduce(
      (font, parent) => katanaResolvedTextFontMetrics(parent, font, css, true),
      KATANA_DEFAULT_TEXT_FONT,
    );
  return katanaResolvedTextFontMetrics(node, inherited, css, true).size;
}
