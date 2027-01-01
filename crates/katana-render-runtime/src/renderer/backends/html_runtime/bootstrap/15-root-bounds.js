const __krrViewportRect = () => {
  const { width, height } = __krrLayoutMetrics();
  return { x: 0, y: 0, width, height, top: 0, right: width, bottom: height, left: 0 };
};
const __krrElementRootBaseBounds = (elementRoot, rootMetadata, rootHasOverflowClip) => {
  if (!elementRoot) return __krrViewportRect();
  if (rootHasOverflowClip && rootMetadata?.paddingEdge) {
    return __krrClipRect(rootMetadata.paddingEdge);
  }
  return elementRoot.getBoundingClientRect();
};
const __krrRootOverflowClip = (metadata) =>
  metadata?.clipsOverflow === true ? metadata.paddingEdge : null;
const __krrRootMarginIsZero = (margin) => margin.every((part) => part.amount === 0);
const __krrRootMarginOffsets = (root, margins) => {
  const [top, right, bottom, left] = margins;
  const resolveHorizontal = (margin) =>
    margin.unit === "%" ? (root.width * margin.amount) / 100 : margin.amount;
  const resolveVertical = (margin) =>
    margin.unit === "%" ? (root.height * margin.amount) / 100 : margin.amount;
  return [
    resolveVertical(top),
    resolveHorizontal(right),
    resolveVertical(bottom),
    resolveHorizontal(left),
  ];
};
const __krrRootClipCorners = (clip) =>
  Array.isArray(clip.corners) &&
  clip.corners.length === 4 &&
  clip.corners.every(
    (corner) => Array.isArray(corner) && corner.length === 2 && corner.every(Number.isFinite),
  )
    ? clip.corners.map(([x, y]) => ({ x: x - __krrLayoutMetrics().scrollX, y }))
    : [
        { x: clip.x - __krrLayoutMetrics().scrollX, y: clip.y },
        { x: clip.x + clip.width - __krrLayoutMetrics().scrollX, y: clip.y },
        { x: clip.x + clip.width - __krrLayoutMetrics().scrollX, y: clip.y + clip.height },
        { x: clip.x - __krrLayoutMetrics().scrollX, y: clip.y + clip.height },
      ];
const __krrExpandedRootClip = (clip, rootBounds, margins) => {
  if (!clip || __krrRootMarginIsZero(margins)) return clip;
  const rawCorners = __krrRootClipCorners(clip);
  const width = Math.hypot(rawCorners[1].x - rawCorners[0].x, rawCorners[1].y - rawCorners[0].y);
  const height = Math.hypot(rawCorners[3].x - rawCorners[0].x, rawCorners[3].y - rawCorners[0].y);
  const [top, right, bottom, left] = __krrRootMarginOffsets(rootBounds, margins);
  if (width === 0 || height === 0) {
    const origin = rawCorners[0];
    const horizontal =
      width > 0
        ? { x: (rawCorners[1].x - origin.x) / width, y: (rawCorners[1].y - origin.y) / width }
        : height > 0
          ? { x: (rawCorners[3].y - origin.y) / height, y: (origin.x - rawCorners[3].x) / height }
          : { x: 1, y: 0 };
    const vertical =
      height > 0
        ? { x: (rawCorners[3].x - origin.x) / height, y: (rawCorners[3].y - origin.y) / height }
        : { x: -horizontal.y, y: horizontal.x };
    const offset = (horizontalOffset, verticalOffset) => [
      origin.x + horizontal.x * horizontalOffset + vertical.x * verticalOffset,
      origin.y + horizontal.y * horizontalOffset + vertical.y * verticalOffset,
    ];
    return {
      ...clip,
      corners: [
        offset(-left, -top),
        offset(right, -top),
        offset(right, bottom),
        offset(-left, bottom),
      ],
      radii: [
        [0, 0],
        [0, 0],
        [0, 0],
        [0, 0],
      ],
      radiusX: 0,
      radiusY: 0,
    };
  }
  const horizontal = {
    x: (rawCorners[1].x - rawCorners[0].x) / width,
    y: (rawCorners[1].y - rawCorners[0].y) / width,
  };
  const vertical = {
    x: (rawCorners[3].x - rawCorners[0].x) / height,
    y: (rawCorners[3].y - rawCorners[0].y) / height,
  };
  const offset = (corner, horizontalOffset, verticalOffset) => ({
    x: corner.x + horizontal.x * horizontalOffset + vertical.x * verticalOffset,
    y: corner.y + horizontal.y * horizontalOffset + vertical.y * verticalOffset,
  });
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
      : [[Number(clip.radiusX) || 0, Number(clip.radiusY) || 0]].concat(
          Array.from({ length: 3 }, () => [Number(clip.radiusX) || 0, Number(clip.radiusY) || 0]),
        );
  const expandedRadii = radii.map(([radiusX, radiusY], index) => {
    const horizontalOffset = index === 0 || index === 3 ? left : right;
    const verticalOffset = index === 0 || index === 1 ? top : bottom;
    return [Math.max(0, radiusX + horizontalOffset), Math.max(0, radiusY + verticalOffset)];
  });
  return {
    ...clip,
    corners: [
      offset(rawCorners[0], -left, -top),
      offset(rawCorners[1], right, -top),
      offset(rawCorners[2], right, bottom),
      offset(rawCorners[3], -left, bottom),
    ].map(({ x, y }) => [x, y]),
    radii: expandedRadii,
    radiusX: Math.max(...expandedRadii.map(([radiusX]) => radiusX)),
    radiusY: Math.max(...expandedRadii.map(([, radiusY]) => radiusY)),
  };
};
