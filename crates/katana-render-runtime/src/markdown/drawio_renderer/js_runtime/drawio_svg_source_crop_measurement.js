function katanaDrawioSourceCropBox(svg, entries) {
  const sourceBox = katanaDrawioUnionBox(entries);
  const offset = katanaDrawioSourceCropOffset(svg, entries);
  return [sourceBox, offset].every(Boolean)
    ? katanaDrawioShiftedSourceCropBox(sourceBox, offset)
    : null;
}
function katanaDrawioSourceCropOffset(svg, entries) {
  return katanaDrawioMedianOffset(katanaDrawioSourceCropOffsets(svg, entries));
}
function katanaDrawioElementBoxWithoutCrispTranslate(element) {
  const box = katanaDrawioElementBox(element);
  const crisp = katanaDrawioElementAncestors(element)
    .map(katanaDrawioCrispTranslate)
    .reduce(katanaDrawioAddPoint, { x: 0, y: 0 });
  return { x: box.x - crisp.x, y: box.y - crisp.y, width: box.width, height: box.height };
}
function katanaDrawioCrispTranslate(node) {
  return String(node.getAttribute?.("transform") ?? "").replaceAll(" ", "") === "translate(0.5,0.5)"
    ? { x: 0.5, y: 0.5 }
    : { x: 0, y: 0 };
}
function katanaDrawioAddPoint(left, right) {
  return { x: left.x + right.x, y: left.y + right.y };
}
function katanaDrawioMeasuredSourceOrigin(svg, entries) {
  const offset = katanaDrawioSourceCropOffset(svg, entries);
  return offset ? { x: -offset.x, y: -offset.y } : null;
}
function katanaDrawioSourceCropOffsets(svg, entries) {
  return entries.map((entry) => katanaDrawioSourceCellOffset(svg, entry)).filter(Boolean);
}
function katanaDrawioSourceCellOffset(svg, entry) {
  const box = katanaDrawioMeasuredSourceCellBox(svg, entry);
  return box ? { x: box.x - entry.x, y: box.y - entry.y } : null;
}
function katanaDrawioMeasuredSourceCellBox(svg, entry) {
  return [katanaDrawioCellGroup(svg, entry.id)]
    .filter(Boolean)
    .map(katanaDrawioCellShapeBox)
    .filter(Boolean)
    .filter((box) => katanaDrawioSimilarSourceBox(box, entry))
    .concat([null])[0];
}
function katanaDrawioSimilarSourceBox(box, entry) {
  return [
    katanaDrawioSimilarSourceSize(box.width, entry.width),
    katanaDrawioSimilarSourceSize(box.height, entry.height),
  ].every(Boolean);
}
function katanaDrawioSimilarSourceSize(actual, expected) {
  return Math.abs(actual - expected) <= Math.max(4, expected * 0.02);
}
function katanaDrawioMedianOffset(offsets) {
  return offsets.length === 0
    ? null
    : {
        x: katanaDrawioMedianValue(offsets.map((offset) => offset.x)),
        y: katanaDrawioMedianValue(offsets.map((offset) => offset.y)),
      };
}
function katanaDrawioMedianValue(values) {
  const sorted = [...values].sort((left, right) => left - right);
  return sorted[Math.floor(sorted.length / 2)];
}
function katanaDrawioShiftedSourceCropBox(box, offset) {
  const precise = [katanaDrawioSourceIsDeviceTemplate(), katanaDrawioIsGanttGridSource()].some(
    Boolean,
  );
  const preciseY = box.y + offset.y - Number(katanaDrawioIsGanttGridSource());
  return {
    x: precise ? box.x + offset.x : Math.floor(box.x + offset.x),
    y: precise ? preciseY : Math.floor(box.y + offset.y),
    width: Math.ceil(box.width),
    height: Math.ceil(box.height),
  };
}
function katanaDrawioIsGanttGridSource() {
  const source = katanaDrawioRequestSource();
  return [
    source.includes("shape=mxgraph.arrows.bent_right_arrow"),
    (source.match(/shape=mxgraph\.flowchart\.process/g) ?? []).length > 20,
  ].every(Boolean);
}
