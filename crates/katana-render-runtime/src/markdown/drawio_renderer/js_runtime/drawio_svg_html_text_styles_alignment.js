function katanaDrawioHtmlTextLeft(style, box) {
  if (katanaDrawioIsFillHtmlTextLabel(style)) {
    return Math.round(box.x - katanaDrawioAppliedLeftPadding());
  }
  if (katanaDrawioIsLeftHtmlTextLabel(style)) {
    if (katanaDrawioUsesExplicitLeftTopHtmlTextLabel(style)) {
      return Math.round(
        box.x -
          katanaDrawioHtmlTextWidth(style, box) -
          katanaDrawioHtmlTextSpacingRight(style) -
          katanaDrawioAppliedLeftPadding(),
      );
    }
    return Math.round(
      box.x - 2 - katanaDrawioHtmlTextSpacingRight(style) - katanaDrawioAppliedLeftPadding(),
    );
  }
  if (katanaDrawioUsesTextShapeWrapInsets(style)) {
    return Math.round(box.x + 2 - katanaDrawioAppliedLeftPadding());
  }
  if (katanaDrawioUsesExplicitHtmlTextSpacing(style)) {
    return Math.round(
      box.x +
        katanaDrawioHtmlTextSpacing(style) +
        katanaDrawioHtmlTextSpacingLeft(style) -
        katanaDrawioRightAlignedHtmlTextOffset(style) -
        katanaDrawioAppliedLeftPadding(),
    );
  }
  if (katanaDrawioIsBottomHtmlTextLabel(style)) {
    return Math.round(box.x + box.width / 2 - katanaDrawioAppliedLeftPadding());
  }
  return Math.round(
    (katanaDrawioIsRightHtmlTextLabel(style)
      ? box.x + box.width + 2 + katanaDrawioHtmlTextSpacingLeft(style)
      : box.x + KATANA_DRAWIO_HTML_TEXT_LEFT_PADDING) - katanaDrawioAppliedLeftPadding(),
  );
}
function katanaDrawioHtmlTextBoxSizeStyle(style, box) {
  if (katanaDrawioIsFillHtmlTextLabel(style)) {
    return [
      `width: ${Math.max(1, Math.round(box.width))}px`,
      `height: ${Math.max(1, Math.round(box.height))}px`,
      "overflow: hidden",
    ];
  }
  if (katanaDrawioStyleValue(style, "overflow") === "hidden") {
    return [`max-height: ${Math.max(1, Math.round(box.height))}px`, "overflow: hidden"];
  }
  return [];
}
function katanaDrawioHtmlTextWhiteSpace(style) {
  return [katanaDrawioIsFillHtmlTextLabel(style), katanaDrawioIsBottomHtmlTextLabel(style)].some(
    Boolean,
  )
    ? "nowrap"
    : "normal";
}
function katanaDrawioHtmlTextContentSizeStyle(style) {
  return katanaDrawioIsFillHtmlTextLabel(style) ? ["width: 100%", "height: 100%"] : [];
}
function katanaDrawioIsFillHtmlTextLabel(style) {
  return katanaDrawioStyleValue(style, "overflow") === "fill";
}
function katanaDrawioIsRightHtmlTextLabel(style) {
  return katanaDrawioStyleValue(style, "labelPosition") === "right";
}
function katanaDrawioIsLeftHtmlTextLabel(style) {
  return katanaDrawioStyleValue(style, "labelPosition") === "left";
}
function katanaDrawioIsSideHtmlTextLabel(style) {
  return [katanaDrawioIsLeftHtmlTextLabel(style), katanaDrawioIsRightHtmlTextLabel(style)].some(
    Boolean,
  );
}
function katanaDrawioIsBottomHtmlTextLabel(style) {
  return [
    [
      katanaDrawioStyleValue(style, "verticalLabelPosition") === "bottom",
      katanaDrawioUsesDefaultBottomImageHtmlTextLabel(style),
    ].some(Boolean),
    !katanaDrawioIsSideHtmlTextLabel(style),
  ].every(Boolean);
}
function katanaDrawioUsesDefaultBottomImageHtmlTextLabel(style) {
  return [
    katanaDrawioIsImageStyle(style),
    katanaDrawioStyleValue(style, "verticalLabelPosition") === "",
  ].every(Boolean);
}
function katanaDrawioIsImageStyle(style) {
  const styleMap = katanaDrawioStyleMap(style);
  return [styleMap.has("image"), styleMap.get("shape") === "image"].some(Boolean);
}
function katanaDrawioUsesExplicitLeftTopHtmlTextLabel(style) {
  return [
    katanaDrawioIsLeftHtmlTextLabel(style),
    katanaDrawioUsesExplicitHtmlTextSpacing(style),
    katanaDrawioStyleValue(style, "verticalLabelPosition") === "top",
  ].every(Boolean);
}
function katanaDrawioHtmlTextColor(style) {
  const color = katanaDrawioTextColor(style);
  return (
    katanaDrawioHtmlTextDarkColor(style, color) ??
    katanaDrawioHtmlTextAdaptiveColor(color) ??
    katanaDrawioResolvedTextColor(color)
  );
}
function katanaDrawioHtmlTextDarkColor(style, color) {
  const value = katanaDrawioColorKey(color);
  return katanaDrawioKeepsLightHtmlTextOnDarkBackground(style, value)
    ? "#ffffff"
    : KATANA_DRAWIO_HTML_TEXT_DARK_COLOR.get(value);
}
function katanaDrawioKeepsLightHtmlTextOnDarkBackground(style, color) {
  return [
    katanaDrawioIsDarkMode(),
    !katanaDrawioHasExplicitHtmlTextFontColor(style),
    katanaDrawioHtmlTextUsesDarkBackground(style),
    KATANA_DRAWIO_HTML_TEXT_LIGHT_ON_DARK_BACKGROUND.has(color),
  ].every(Boolean);
}
function katanaDrawioHasExplicitHtmlTextFontColor(style) {
  const color = katanaDrawioColorKey(katanaDrawioStyleValue(style, "fontColor"));
  return !["", "default"].includes(color);
}
function katanaDrawioHtmlTextUsesDarkBackground(style) {
  return [katanaDrawioHtmlTextUsesTransparentFill(style), katanaDrawioIsTextShapeStyle(style)].some(
    Boolean,
  );
}
function katanaDrawioHtmlTextUsesTransparentFill(style) {
  return ["", "none"].includes(katanaDrawioColorKey(katanaDrawioStyleValue(style, "fillColor")));
}
function katanaDrawioHtmlTextAdaptiveColor(color) {
  const adaptiveColor = [
    katanaDrawioIsDarkMode(),
    katanaDrawioCanUseAdaptiveSourceColor(color),
  ].every(Boolean)
    ? katanaDrawioAdaptiveDarkColor(color)
    : "";
  return (
    katanaDrawioColorMapForTheme().get(katanaDrawioColorKey(color)) ||
    katanaDrawioColorMapForTheme().get(katanaDrawioColorKey(adaptiveColor)) ||
    adaptiveColor ||
    undefined
  );
}
function katanaDrawioCanUseAdaptiveSourceColor(color) {
  return [
    katanaDrawioParsedColor(katanaDrawioColorKey(color)),
    typeof katanaDrawioMxUtils()?.getLightDarkColor === "function",
  ].every(Boolean);
}
function katanaDrawioAdaptiveDarkColor(color) {
  const value = katanaDrawioColorKey(color);
  return katanaDrawioOfficialDarkColor(value) || katanaDrawioFallbackDarkColor(value);
}
