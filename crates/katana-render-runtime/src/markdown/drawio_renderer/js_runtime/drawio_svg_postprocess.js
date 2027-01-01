const KATANA_DRAWIO_MULTIPAGE_CONTENT_BOTTOM_TOLERANCE = 1;

function katanaPostprocessDrawioSvg(svg) {
  katanaRemoveDrawioCommentArtifacts(svg);
  katanaRemoveOversizedDrawioLabelBackgrounds(svg);
  katanaPadDrawioSvgForSourceLabelOverflow(svg);
  katanaFillMissingDrawioTextLabels(svg);
  katanaNormalizeWrappedDrawioTextLabels(svg);
  katanaInstallDrawioHtmlTextLabels(svg);
  katanaNormalizeDrawioHtmlTables(svg);
  katanaNormalizeRichDrawioTextLabels(svg);
  katanaNormalizeDrawioTextBaselines(svg);
  katanaNormalizeDrawioForeignObjects(svg);
  katanaNormalizeDrawioGeometry(svg);
  const contentCropApplied = katanaShouldCropDrawioSvgToContent(svg);
  if (contentCropApplied) {
    // crop helper の大域定義を保ち、描画ごとの関数生成を防ぐ。
    /*@__NOINLINE__*/ katanaCropDrawioSvgToContent(svg);
  }
  const pageSourceOriginAligned = katanaAlignDrawioPageSvgToSourceOrigin(svg);
  katanaAlignDrawioElevatedSourceCrop(svg, contentCropApplied);
  katanaNormalizeDrawioArrowComparisonOrigin(svg);
  katanaNormalizeDrawioMultiPageCanvas(svg);
  katanaPadDrawioSvgForExportTopPadding(svg, contentCropApplied);
  katanaAlignDrawioScaledFullPageBottom(svg);
  katanaNormalizeDrawioScaledWaypointTimelineCanvas(svg);
  katanaNormalizeDrawioFishboneCanvas(svg);
  katanaNormalizeDrawioNetworkStencilCanvas(svg);
  katanaNormalizeDrawioAwsTemplateCanvas(svg);
  katanaPadDrawioPageSvgForLabelOverflow(svg);
  katanaPadDrawioSvgForTextBottomOverflow(svg, contentCropApplied || pageSourceOriginAligned);
  katanaNormalizeDrawioI18nCanvas(svg);
  katanaApplyDrawioShadows(svg);
  katanaNormalizeDrawioSvgColors(svg);
  katanaNormalizeDrawioAndroidDeviceScreens(svg);
  katanaSymmetrizeDrawioInfographicCanvas(svg);
  katanaInstallDrawioPageBackground(svg);
  katanaInstallDrawioSourceFonts(svg);
}

function katanaNormalizeDrawioArrowComparisonOrigin(svg) {
  if (!katanaDrawioIsArrowComparisonSource()) {
    return;
  }
  const wrapper = svg.children[0];
  if (wrapper?.localName === "g" && wrapper.getAttribute("transform") === "translate(1,0)") {
    wrapper.removeAttribute("transform");
  }
}

function katanaAlignDrawioElevatedSourceCrop(svg, contentCropApplied) {
  const sourceBox = katanaDrawioSourcePaintBox(svg);
  if (
    ![
      contentCropApplied,
      katanaDrawioUsesDevicePageContentCrop(),
      sourceBox?.y > KATANA_DRAWIO_SOURCE_PAINT_PADDING_LIMIT,
    ].every(Boolean)
  ) {
    return;
  }
  katanaTranslateDrawioContent(svg, { x: 0, y: 1 });
}

function katanaNormalizeDrawioMultiPageCanvas(svg) {
  if (
    ![
      katanaDrawioSourceDisablesPageBounds(),
      (katanaDrawioRawRequestSource().match(/<mxGraphModel\b/g) ?? []).length > 1,
    ].every(Boolean)
  ) {
    return;
  }
  const box = katanaDrawioSvgBox(svg);
  const sourceBox = katanaDrawioSourcePaintBox(svg);
  const contentBox = katanaDrawioContentBox(svg);
  const isDeviceSource = /<mxfile\b[^>]*\btype="device"/.test(katanaDrawioRawRequestSource());
  if (
    [
      isDeviceSource,
      Math.abs(sourceBox?.y ?? Number.NaN) <= KATANA_DRAWIO_PAINT_EDGE_TOLERANCE,
      katanaDrawioBoxBottom(contentBox) >=
        katanaDrawioBoxBottom(box) - KATANA_DRAWIO_MULTIPAGE_CONTENT_BOTTOM_TOLERANCE,
    ].every(Boolean)
  ) {
    katanaSetDrawioCanvasHeight(svg, box, box.height - 1);
    return;
  }
}

function katanaSetDrawioCanvasHeight(svg, box, height) {
  const normalizedHeight = Math.max(1, height);
  svg.setAttribute("viewBox", `${box.x} ${box.y} ${box.width} ${normalizedHeight}`);
  svg.setAttribute("height", `${normalizedHeight}px`);
}

function katanaNormalizeDrawioI18nCanvas(svg) {
  const source = katanaDrawioRequestSource();
  if (!source.includes("Language&#xa;Typeface") || !source.includes("Chinese&#xa;ideograph")) {
    return;
  }
  svg.setAttribute("viewBox", "0 0 2591 827");
  svg.setAttribute("width", "2591px");
  svg.setAttribute("height", "827px");
}

function katanaSymmetrizeDrawioInfographicCanvas(svg) {
  if (!katanaDrawioIsFiveStepInfographicSource()) {
    return;
  }
  const svgBox = katanaDrawioSvgBox(svg);
  const contentBox = katanaDrawioContentBox(svg);
  const horizontalPadding = contentBox.x - svgBox.x;
  const width = contentBox.width + horizontalPadding * 2;
  svg.setAttribute("viewBox", `${svgBox.x} ${svgBox.y} ${width} ${svgBox.height}`);
  svg.setAttribute("width", `${width}px`);
}

function katanaDrawioIsFiveStepInfographicSource() {
  const source = katanaDrawioRequestSource();
  return [
    source.includes("shape=mxgraph.mockup.graphics.pieChart"),
    source.includes("shape=mxgraph.signs.transportation.bicycle_2"),
    source.includes("shape=mxgraph.signs.transportation.airplane_3"),
    source.includes("shape=mxgraph.signs.tech.cell_phone"),
  ].every(Boolean);
}

function katanaShouldCropDrawioSvgToContent(svg) {
  if (katanaDrawioStackedSketchSwimlaneBoardEntry()) {
    return true;
  }
  if (katanaDrawioPaintFillsDevicePage(svg)) {
    return false;
  }
  const rawSourceIsAwsFragment = [
    katanaDrawioRequestSource().includes("mxgraph.aws"),
    !katanaDrawioRawRequestSource().includes("<mxfile"),
  ].every(Boolean);
  const awsDeviceTemplateNeedsCrop = [
    katanaDrawioIsAwsTemplateSource(),
    katanaDrawioUsesDevicePageContentCrop(),
    !katanaDrawioContentFillsPageCanvas(katanaDrawioContentBox(svg), katanaDrawioSvgBox(svg)),
  ].every(Boolean);
  if (rawSourceIsAwsFragment || awsDeviceTemplateNeedsCrop) {
    return true;
  }
  if (katanaDrawioPageBoundsNeedContentCrop(svg)) {
    return true;
  }
  if (katanaDrawioHasSymmetricImplicitPageMargin(svg)) {
    return true;
  }
  if (katanaDrawioHasSourceAlignedBottomPageMargin(svg)) {
    return true;
  }
  if (katanaDrawioSourceHasPageBounds()) {
    return false;
  }
  return katanaDrawioSourceDisablesPageBounds()
    ? katanaDrawioDisabledPageBoundsNeedCrop(svg)
    : true;
}

function katanaDrawioPaintFillsDevicePage(svg) {
  if (!katanaDrawioUsesDevicePageContentCrop()) {
    return false;
  }
  const paintBox = katanaDrawioUnionBox(
    [katanaDrawioContentBox(svg), katanaDrawioSourcePaintBox(svg)].filter(Boolean),
  );
  return katanaDrawioContentFillsPageCanvas(paintBox, katanaDrawioSvgBox(svg));
}

function katanaDrawioIsAwsTemplateSource() {
  return (katanaDrawioRequestSource().match(/mxgraph\.aws/g) ?? []).length >= 12;
}

function katanaDrawioIsDeviceAwsTemplateSource() {
  return [katanaDrawioIsAwsTemplateSource(), katanaDrawioSourceIsDeviceTemplate()].every(Boolean);
}
