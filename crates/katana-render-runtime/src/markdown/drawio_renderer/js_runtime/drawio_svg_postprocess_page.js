function katanaDrawioHasSymmetricImplicitPageMargin(svg) {
  const model = katanaDrawioRequestSource().match(/<mxGraphModel\b[^>]*>/)?.[0] ?? "";
  const box = katanaDrawioSvgBox(svg);
  const sourceBox = katanaDrawioSourcePaintBox(svg);
  if (
    ![
      katanaDrawioSourceIsDeviceTemplate(),
      katanaDrawioSourceHasPageBounds(),
      sourceBox,
      !/\bbackground=/.test(model),
      sourceBox?.y > 0,
      sourceBox?.y <= KATANA_DRAWIO_SOURCE_PAINT_PADDING_LIMIT,
      Math.abs(box.width - sourceBox?.width) <= KATANA_DRAWIO_PAINT_EDGE_TOLERANCE,
    ].every(Boolean)
  ) {
    return false;
  }
  const verticalMargin = box.height - sourceBox.height;
  return Math.abs(verticalMargin - sourceBox.y * 2) <= KATANA_DRAWIO_PAINT_EDGE_TOLERANCE;
}
function katanaDrawioHasSourceAlignedBottomPageMargin(svg) {
  const box = katanaDrawioSvgBox(svg);
  const sourceBox = katanaDrawioSourcePaintBox(svg);
  if (!sourceBox) {
    return false;
  }
  return [
    katanaDrawioSourceIsDeviceTemplate(),
    katanaDrawioSourceHasPageBounds(),
    sourceBox.y > KATANA_DRAWIO_PAINT_EDGE_TOLERANCE,
    sourceBox.y <= KATANA_DRAWIO_SOURCE_PAINT_PADDING_LIMIT,
    Math.abs(box.width - sourceBox.width) <= KATANA_DRAWIO_PAINT_EDGE_TOLERANCE,
    Math.abs(katanaDrawioBoxBottom(box) - katanaDrawioBoxBottom(sourceBox)) <=
      KATANA_DRAWIO_PAINT_EDGE_TOLERANCE,
  ].every(Boolean);
}
function katanaDrawioIsAwsSaasSource() {
  const source = katanaDrawioRequestSource();
  return [
    "RDS &lt;br&gt;Master",
    "Elastic Load Balancing",
    "CloudFront &lt;br",
    "Auto&lt;br&gt;Scaling",
  ].every((label) => source.includes(label));
}
function katanaDrawioSourceHasPageBounds() {
  return /<mxGraphModel\b[^>]*\bpage="1"/.test(katanaDrawioRequestSource());
}
function katanaDrawioSourceDisablesPageBounds() {
  return /<mxGraphModel\b[^>]*\bpage="0"/.test(katanaDrawioRequestSource());
}
function katanaDrawioDisabledPageBoundsNeedCrop(svg) {
  const sourceBox = katanaDrawioSourceContentBox(svg);
  const svgBox = katanaDrawioSvgBox(svg);
  return [
    katanaDrawioSourceModelCount() === 1,
    sourceBox,
    [svgBox.width > sourceBox?.width * 1.25, svgBox.height > sourceBox?.height * 1.25].some(
      Boolean,
    ),
  ].every(Boolean);
}
function katanaDrawioPageBoundsNeedContentCrop(svg) {
  if (katanaDrawioSourceHasRotatedShapes()) {
    return false;
  }
  const sourceBox = katanaDrawioSourceContentBox(svg);
  const svgBox = katanaDrawioSvgBox(svg);
  const overflowRatio = katanaDrawioSourceIsDeviceTemplate() ? 1.05 : 1.25;
  return [
    katanaDrawioSourceHasPageBounds(),
    katanaDrawioSourceIsDeviceTemplate(),
    katanaDrawioSourceHasTransparentPageBackground(),
    katanaDrawioSourceModelCount() === 1,
    sourceBox,
    !katanaDrawioContentFillsPageCanvas(katanaDrawioContentBox(svg), svgBox),
    [
      svgBox.width > sourceBox?.width * overflowRatio,
      svgBox.height > sourceBox?.height * overflowRatio,
    ].some(Boolean),
  ].every(Boolean);
}
function katanaDrawioContentFillsPageCanvas(contentBox, svgBox) {
  return [contentBox.width >= svgBox.width * 0.95, contentBox.height >= svgBox.height * 0.95].every(
    Boolean,
  );
}
function katanaDrawioSourceHasRotatedShapes() {
  return /\bstyle="[^"]*\brotation=(?!0(?:;|"))-?\d/.test(katanaDrawioRequestSource());
}
function katanaDrawioSourceIsDeviceTemplate() {
  return /<mxfile\b[^>]*\btype="device"/.test(katanaDrawioRawRequestSource());
}
function katanaDrawioSourceHasTransparentPageBackground() {
  const model = katanaDrawioRequestSource().match(/<mxGraphModel\b[^>]*>/)?.[0] ?? "";
  return !/\bbackground="/.test(model) || /\bbackground="none"/.test(model);
}
function katanaDrawioSourceModelCount() {
  return (katanaDrawioRequestSource().match(/<mxGraphModel\b/g) ?? []).length;
}
function katanaPadDrawioSvgForSourceLabelOverflow(svg) {
  const box = katanaDrawioSvgBox(svg);
  const contentBox = katanaDrawioOverflowPaintBox(svg) ?? katanaDrawioEmptyContentBox();
  const overflowBox = katanaDrawioUnionBox(
    [contentBox, katanaDrawioPlainSourceLabelBox(svg)].filter(Boolean),
  );
  const sourcePadding = katanaDrawioSourceLeftLabelPadding(svg);
  const useRenderedOverflow = [
    !katanaDrawioRawRequestSource().includes("<mxfile"),
    katanaDrawioSourceDisablesPageBounds(),
    /<mxGraphModel\b[^>]*\bpageScale="(?!1(?:\.0+)?")[^"]+"/.test(katanaDrawioRequestSource()),
  ].some(Boolean);
  const leftPadding = Math.max(
    [sourcePadding > 0, contentBox.x < sourcePadding / 2].every(Boolean) ? sourcePadding : 0,
    useRenderedOverflow ? katanaDrawioSignificantOverflow(box.x - overflowBox.x) : 0,
  );
  const rightPadding = useRenderedOverflow
    ? katanaDrawioSignificantOverflow(katanaDrawioBoxRight(overflowBox) - katanaDrawioBoxRight(box))
    : 0;
  if ([leftPadding, rightPadding].some((padding) => padding > 0)) {
    katanaApplyDrawioHorizontalPadding(svg, leftPadding, rightPadding);
  }
}
function katanaPadDrawioPageSvgForLabelOverflow(svg) {
  if (
    ![
      katanaDrawioSourceIsDeviceTemplate(),
      katanaDrawioSourceHasPageBounds(),
      katanaDrawioRawRequestSource().includes("<mxfile"),
    ].every(Boolean)
  ) {
    return;
  }
  const box = katanaDrawioSvgBox(svg);
  const overflowBox = katanaDrawioUnionBox(
    [katanaDrawioOverflowPaintBox(svg), katanaDrawioPlainSourceLabelBox(svg)].filter(Boolean),
  );
  const leftPadding = katanaDrawioPageLabelOverflowPadding(box.x - overflowBox.x);
  const model = katanaDrawioRequestSource().match(/<mxGraphModel\b[^>]*>/)?.[0] ?? "";
  const rightPadding = !/\bbackground=/.test(model)
    ? katanaDrawioPageLabelOverflowPadding(
        katanaDrawioBoxRight(overflowBox) - katanaDrawioBoxRight(box),
      )
    : 0;
  if ([leftPadding, rightPadding].some((padding) => padding > 0)) {
    katanaApplyDrawioHorizontalPadding(svg, leftPadding, rightPadding);
  }
}
function katanaDrawioOverflowPaintBox(svg) {
  return katanaDrawioUnionBox(
    katanaDrawioContentElements(svg)
      .filter((element) => !katanaDrawioHasEquivalentHtmlAlternative(element))
      .map(katanaDrawioElementBox)
      .filter(katanaDrawioHasArea),
  );
}
function katanaDrawioPageLabelOverflowPadding(value) {
  const padding = katanaDrawioSignificantOverflow(value);
  return padding > 0 ? Math.ceil(padding * 1.15) : 0;
}
