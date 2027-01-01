function katanaDrawioExportPaddedBox(svg, box) {
  return {
    width:
      box.width +
      katanaDrawioShadowExportRightPadding(svg, box) +
      katanaDrawioExportRightEdgePadding(svg),
    height:
      box.height +
      katanaDrawioExportBottomPadding() +
      katanaDrawioShadowExportBottomPadding(svg, box) +
      katanaDrawioExportBottomEdgePadding(svg),
  };
}
function katanaDrawioExportRightEdgePadding(svg) {
  return katanaDrawioUsesDevicePageContentCrop()
    ? Number(katanaDrawioRenderedContentOverflowsSourcePaint(svg, katanaDrawioBoxRight))
    : 1;
}
function katanaDrawioExportBottomEdgePadding(svg) {
  if (!katanaDrawioUsesDevicePageContentCrop()) {
    return 1;
  }
  if (!katanaDrawioRenderedContentOverflowsSourcePaint(svg, katanaDrawioBoxBottom)) {
    return 0;
  }
  return katanaDrawioSourcePaintBox(svg)?.y > KATANA_DRAWIO_SOURCE_PAINT_PADDING_LIMIT ? 2 : 1;
}
function katanaDrawioRenderedContentOverflowsSourcePaint(svg, edge) {
  const sourceBox = katanaDrawioPreferredSourceBox(svg);
  const contentBox = katanaDrawioContentBox(svg);
  return [
    sourceBox,
    contentBox,
    edge(contentBox) >
      edge(sourceBox ?? katanaDrawioEmptyContentBox()) + KATANA_DRAWIO_PAINT_EDGE_TOLERANCE,
  ].every(Boolean);
}
function katanaDrawioExportBottomPadding() {
  return katanaDrawioHasExternalImageSource()
    ? KATANA_DRAWIO_EXTERNAL_IMAGE_EXPORT_BOTTOM_PADDING
    : 0;
}
function katanaDrawioShadowExportRightPadding(svg, box) {
  return katanaDrawioShadowTouchesExportRight(svg, box)
    ? KATANA_DRAWIO_SHADOW_EXPORT_RIGHT_PADDING
    : 0;
}
function katanaDrawioShadowExportBottomPadding(svg, box) {
  return katanaDrawioShadowTouchesExportBottom(svg, box)
    ? katanaDrawioShadowExportBottomExtent()
    : 0;
}
function katanaDrawioShadowExportBottomExtent() {
  return katanaDrawioUsesDevicePageContentCrop()
    ? KATANA_DRAWIO_DEVICE_SHADOW_EXPORT_BOTTOM_PADDING
    : KATANA_DRAWIO_SHADOW_EXPORT_BOTTOM_PADDING;
}
function katanaDrawioShadowTouchesExportRight(svg, box) {
  const shadowBox = katanaDrawioShadowContentBox(svg);
  return [
    shadowBox,
    katanaDrawioBoxRight(shadowBox ?? katanaDrawioEmptyContentBox()) >=
      katanaDrawioBoxRight(box) - KATANA_DRAWIO_PAINT_EDGE_TOLERANCE,
  ].every(Boolean);
}
function katanaDrawioShadowTouchesExportBottom(svg, box) {
  const shadowBox = katanaDrawioShadowContentBox(svg);
  return [
    shadowBox,
    katanaDrawioBoxBottom(shadowBox ?? katanaDrawioEmptyContentBox()) >=
      katanaDrawioBoxBottom(box) - KATANA_DRAWIO_PAINT_EDGE_TOLERANCE,
  ].every(Boolean);
}
function katanaDrawioShadowContentBox(svg) {
  return katanaDrawioUnionBox(
    katanaDrawioContentElements(svg)
      .filter(katanaDrawioElementCellHasShadowStyle)
      .map(katanaDrawioElementBox)
      .filter(katanaDrawioHasArea),
  );
}
function katanaDrawioUsesDevicePageContentCrop() {
  return [
    katanaDrawioSourceHasPageBounds(),
    katanaDrawioSourceIsDeviceTemplate(),
    katanaDrawioSourceHasTransparentPageBackground(),
    katanaDrawioSourceModelCount() === 1,
  ].every(Boolean);
}
function katanaDrawioHasExternalImageSource() {
  return /(?:^|;)image=https?:\/\//.test(katanaDrawioRequestSource());
}
function katanaTranslateDrawioContent(svg, box) {
  const wrapper = document.createElementNS("http://www.w3.org/2000/svg", "g");
  wrapper.setAttribute("transform", `translate(${-box.x},${-box.y})`);
  Array.from(svg.childNodes).forEach((child) => {
    wrapper.appendChild(child);
  });
  svg.appendChild(wrapper);
}
function katanaDrawioNodeWidth(node) {
  return katanaDrawioCssPixels(node.getAttribute("width"));
}
