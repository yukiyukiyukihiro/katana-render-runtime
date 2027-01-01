function katanaDrawioHtmlTextOuterStyle(style, box) {
  return [
    "display: flex",
    `align-items: unsafe ${katanaDrawioHtmlTextAlignItems(style)}`,
    `justify-content: unsafe ${katanaDrawioHtmlTextJustifyContent(style)}`,
    `width: ${katanaDrawioHtmlTextWidth(style, box)}px`,
    `height: ${katanaDrawioHtmlTextHeight(style, box)}px`,
    `padding-top: ${katanaDrawioHtmlTextTop(style, box)}px`,
    `margin-left: ${katanaDrawioHtmlTextLeft(style, box)}px`,
  ].join("; ");
}

function katanaDrawioHtmlTextBoxStyle(style, box) {
  return [
    "box-sizing: border-box",
    "font-size: 0",
    `text-align: ${katanaDrawioTextAlign(style)}`,
    ...katanaDrawioHtmlTextBoxSizeStyle(style, box),
    `color: ${katanaDrawioTextColor(style)}`,
    "",
  ].join("; ");
}

function katanaDrawioHtmlTextContentStyle(style) {
  return [
    "display: inline-block",
    `font-size: ${katanaDrawioFontSize(style)}px`,
    `font-family: ${katanaDrawioHtmlFontFamily(style)}`,
    `color: ${katanaDrawioHtmlTextColor(style)}`,
    "line-height: 1.2",
    "pointer-events: all",
    ...katanaDrawioHtmlTextContentSizeStyle(style),
    `white-space: ${katanaDrawioHtmlTextWhiteSpace(style)}`,
    "word-wrap: normal",
    "",
  ].join("; ");
}

function katanaDrawioHtmlTextAlignItems(style) {
  return (
    KATANA_DRAWIO_HTML_TEXT_ALIGN_ITEMS.get(katanaDrawioHtmlTextVerticalAlign(style)) ?? "center"
  );
}

function katanaDrawioHtmlTextVerticalAlign(style) {
  return katanaDrawioStyleValueFromMap(
    style,
    "verticalAlign",
    katanaDrawioDefaultVerticalAlign(style),
  );
}

function katanaDrawioHtmlTextJustifyContent(style) {
  return (
    KATANA_DRAWIO_HTML_TEXT_JUSTIFY_CONTENT.get(
      katanaDrawioStyleValueFromMap(style, "align", katanaDrawioDefaultAlign(style)),
    ) ?? "center"
  );
}

function katanaDrawioTextAlign(style) {
  return katanaDrawioStyleValueFromMap(style, "align", katanaDrawioDefaultAlign(style));
}

function katanaDrawioDefaultAlign(style) {
  return katanaDrawioIsTextShapeStyle(style) ? "left" : "center";
}

function katanaDrawioDefaultVerticalAlign(style) {
  if (katanaDrawioUsesDefaultBottomImageHtmlTextLabel(style)) {
    return "top";
  }
  return katanaDrawioIsTextShapeStyle(style) ? "top" : "middle";
}

function katanaDrawioIsTextShapeStyle(style) {
  return [
    katanaDrawioStyleMap(style).has("text"),
    katanaDrawioStyleValue(style, "shape") === "text",
  ].some(Boolean);
}

function katanaDrawioHtmlFontFamily(style) {
  const family = katanaDrawioStyleValueFromMap(style, "fontFamily", "Helvetica");
  return family.includes(" ") ? `'${family}'` : family;
}

function katanaDrawioHtmlTextTop(style, box) {
  if (katanaDrawioIsFillHtmlTextLabel(style)) {
    return Math.round(box.y);
  }
  if (katanaDrawioIsBottomHtmlTextLabel(style)) {
    return Math.round(box.y + box.height + 7 + katanaDrawioHtmlTextSpacingTop(style));
  }
  if (katanaDrawioUsesExplicitLeftTopHtmlTextLabel(style)) {
    return Math.round(box.y - katanaDrawioHtmlTextSpacingBottom(style) - 3);
  }
  if (katanaDrawioUsesTextShapeWrapInsets(style)) {
    return Math.round(box.y + 2);
  }
  if (katanaDrawioUsesExplicitHtmlTextSpacing(style) && katanaDrawioHtmlTextAlignTop(style)) {
    return Math.round(
      box.y +
        katanaDrawioHtmlTextSpacing(style) +
        katanaDrawioHtmlTextSpacingTop(style) +
        5 +
        katanaDrawioHtmlTextOfficialTopOffset(),
    );
  }
  const alignment = katanaDrawioHtmlTextVerticalAlign(style);
  const textTop = (
    KATANA_DRAWIO_HTML_TEXT_TOP_BY_ALIGNMENT.get(alignment) ?? katanaDrawioMiddleHtmlTextTop
  )(box);
  return Math.round(textTop + katanaDrawioMiddleHtmlTextSpacingTop(style, alignment));
}

function katanaDrawioTopHtmlTextTop(box) {
  return box.y + KATANA_DRAWIO_HTML_TEXT_TOP_PADDING;
}

function katanaDrawioMiddleHtmlTextTop(box) {
  return box.y + box.height / 2;
}

function katanaDrawioMiddleHtmlTextSpacingTop(style, alignment) {
  return alignment === "middle" ? katanaDrawioHtmlTextSpacingTop(style) / 2 : 0;
}

function katanaDrawioBottomHtmlTextTop(box) {
  return box.y + box.height - KATANA_DRAWIO_HTML_TEXT_BOTTOM_PADDING;
}

function katanaDrawioHtmlTextOfficialTopOffset() {
  return katanaDrawioHasDarkCubePageTop() ? 3 : 0;
}

function katanaDrawioHtmlTextWidth(style, box) {
  if (katanaDrawioIsFillHtmlTextLabel(style)) {
    return Math.max(1, Math.round(box.width + 2));
  }
  if (katanaDrawioIsBottomHtmlTextLabel(style)) {
    return 1;
  }
  if (katanaDrawioUsesExplicitLeftTopHtmlTextLabel(style)) {
    return Math.max(1, Math.round(box.width + 2));
  }
  if (katanaDrawioUsesTextShapeWrapInsets(style)) {
    return Math.max(1, Math.round(box.width - 2));
  }
  if (katanaDrawioUsesExplicitHtmlTextSpacing(style)) {
    return Math.max(1, Math.round(box.width - katanaDrawioHtmlTextHorizontalSpacing(style) + 2));
  }
  return katanaDrawioIsSideHtmlTextLabel(style) ? 1 : Math.max(1, Math.round(box.width - 2));
}

function katanaDrawioHtmlTextHeight(style, box) {
  return katanaDrawioIsFillHtmlTextLabel(style) ? Math.max(1, Math.round(box.height)) : 1;
}
