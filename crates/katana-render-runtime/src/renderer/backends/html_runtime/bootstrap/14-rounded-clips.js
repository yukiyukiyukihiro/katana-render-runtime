const __krrClipCorners = (clip) => {
  const { scrollX, scrollY } = __krrLayoutMetrics();
  if (
    Array.isArray(clip.corners) &&
    clip.corners.length === 4 &&
    clip.corners.every(
      (corner) => Array.isArray(corner) && corner.length === 2 && corner.every(Number.isFinite),
    )
  ) {
    return clip.corners.map(([x, y]) => ({ x: x - scrollX, y: y - scrollY }));
  }
  return __krrRectPolygon(__krrClipRect(clip));
};
const __krrRoundedClipPolygon = (clip) => {
  const corners = __krrClipCorners(clip);
  const width = Math.hypot(corners[1].x - corners[0].x, corners[1].y - corners[0].y);
  const height = Math.hypot(corners[2].x - corners[1].x, corners[2].y - corners[1].y);
  const fallbackRadius = [
    [Number(clip.radiusX) || 0, Number(clip.radiusY) || 0],
    [Number(clip.radiusX) || 0, Number(clip.radiusY) || 0],
    [Number(clip.radiusX) || 0, Number(clip.radiusY) || 0],
    [Number(clip.radiusX) || 0, Number(clip.radiusY) || 0],
  ];
  const radii =
    Array.isArray(clip.radii) &&
    clip.radii.length === 4 &&
    clip.radii.every(
      (radius) =>
        Array.isArray(radius) &&
        radius.length === 2 &&
        radius.every((value) => Number.isFinite(value)),
    )
      ? clip.radii
      : fallbackRadius;
  if (width === 0 || height === 0) return corners;
  const normalizedRadii = radii.map(([radiusX, radiusY]) => [
    Math.max(0, radiusX),
    Math.max(0, radiusY),
  ]);
  const horizontalScale = Math.min(
    1,
    width /
      Math.max(
        normalizedRadii[0][0] + normalizedRadii[1][0],
        normalizedRadii[2][0] + normalizedRadii[3][0],
        width,
      ),
  );
  const verticalScale = Math.min(
    1,
    height /
      Math.max(
        normalizedRadii[0][1] + normalizedRadii[3][1],
        normalizedRadii[1][1] + normalizedRadii[2][1],
        height,
      ),
  );
  const scaledRadii = normalizedRadii.map(([radiusX, radiusY]) => [
    radiusX * horizontalScale,
    radiusY * verticalScale,
  ]);
  if (scaledRadii.every(([radiusX, radiusY]) => radiusX === 0 || radiusY === 0)) {
    return corners;
  }
  const origin = corners[0];
  const horizontal = {
    x: (corners[1].x - origin.x) / width,
    y: (corners[1].y - origin.y) / width,
  };
  const vertical = {
    x: (corners[3].x - origin.x) / height,
    y: (corners[3].y - origin.y) / height,
  };
  const pointAt = (x, y) => ({
    x: origin.x + horizontal.x * x + vertical.x * y,
    y: origin.y + horizontal.y * x + vertical.y * y,
  });
  const arcs = [
    [width - scaledRadii[1][0], scaledRadii[1][1], -Math.PI / 2, 0],
    [width - scaledRadii[2][0], height - scaledRadii[2][1], 0, Math.PI / 2],
    [scaledRadii[3][0], height - scaledRadii[3][1], Math.PI / 2, Math.PI],
    [scaledRadii[0][0], scaledRadii[0][1], Math.PI, Math.PI * 1.5],
  ];
  return arcs.flatMap(([centerX, centerY, start, end], arcIndex) =>
    Array.from({ length: 9 }, (_, index) => {
      const angle = start + ((end - start) * index) / 8;
      const [radiusX, radiusY] = scaledRadii[(arcIndex + 1) % 4];
      return pointAt(centerX + radiusX * Math.cos(angle), centerY + radiusY * Math.sin(angle));
    }),
  );
};
const __krrClipFragment = (fragment, boundary, clips) => {
  let polygon = __krrPolygonIntersection(__krrRectPolygon(fragment), __krrRectPolygon(boundary));
  for (const clip of clips) polygon = __krrActivePolygonIntersection(polygon, clip);
  return { polygon, rect: __krrPolygonRect(polygon) };
};
