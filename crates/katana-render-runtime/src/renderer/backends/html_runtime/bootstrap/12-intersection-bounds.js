const __krrLayoutMetrics = () => JSON.parse(__krrNativeDom("layoutMetrics"));
Object.defineProperties(globalThis, {
  innerWidth: { get: () => __krrLayoutMetrics().width },
  innerHeight: { get: () => __krrLayoutMetrics().height },
  pageXOffset: { get: () => __krrLayoutMetrics().scrollX },
  scrollX: { get: () => __krrLayoutMetrics().scrollX },
  pageYOffset: { get: () => __krrLayoutMetrics().scrollY },
  scrollY: { get: () => __krrLayoutMetrics().scrollY },
});
const __krrIntersectionObservers = new Set();
let __krrIntersectionLayoutMetricsReady = false;
const __krrResizeObservers = new Set();
const __krrIntersectionRect = (first, second) => {
  const left = Math.max(first.left, second.left);
  const top = Math.max(first.top, second.top);
  const right = Math.min(first.right, second.right);
  const bottom = Math.min(first.bottom, second.bottom);
  const width = Math.max(0, right - left);
  const height = Math.max(0, bottom - top);
  return { x: left, y: top, width, height, top, right: left + width, bottom: top + height, left };
};
const __krrEmptyIntersectionRect = () => ({
  x: 0,
  y: 0,
  width: 0,
  height: 0,
  top: 0,
  right: 0,
  bottom: 0,
  left: 0,
});
const __krrBoundingIntersectionRect = (rects) => {
  if (rects.length === 0) return __krrEmptyIntersectionRect();
  const left = Math.min(...rects.map((rect) => rect.left));
  const top = Math.min(...rects.map((rect) => rect.top));
  const right = Math.max(...rects.map((rect) => rect.right));
  const bottom = Math.max(...rects.map((rect) => rect.bottom));
  return { x: left, y: top, width: right - left, height: bottom - top, top, right, bottom, left };
};
const __krrRectHasCrossedEdges = (rect) => rect.left > rect.right || rect.top > rect.bottom;
const __krrRectsIntersectOrAreEdgeAdjacent = (first, second) =>
  first.left <= second.right &&
  second.left <= first.right &&
  first.top <= second.bottom &&
  second.top <= first.bottom;
const __krrClippedRootBounds = (rootBounds, clips) => {
  if (__krrRectHasCrossedEdges(rootBounds)) {
    return { rect: rootBounds, separated: true };
  }
  return clips.reduce(
    (state, clip) => {
      const clipRect = __krrClipRect(clip);
      const clipped = __krrClipFragment(state.rect, state.rect, [clip]);
      return {
        rect: clipped.rect,
        separated: state.separated || !__krrRectsIntersectOrAreEdgeAdjacent(state.rect, clipRect),
      };
    },
    { rect: rootBounds, separated: false },
  );
};
const __krrObservedElementBox = (element) => ({
  boundingClientRect: element.getBoundingClientRect(),
  isPresent: __krrNativeDom("layoutBoxPresent", element.__krrNodeId) === "1",
  metadata: JSON.parse(__krrNativeDom("intersectionMetadata", element.__krrNodeId)),
});
const __krrPathNodeIndex = (path, nodeId) =>
  Array.isArray(path) ? path.findIndex((value) => String(value) === String(nodeId)) : -1;
const __krrTargetIsDescendantOfRoot = (target, root) => {
  const path = __krrNativeDom("eventPath", target.__krrNodeId);
  return __krrPathNodeIndex(path.slice(1), root.__krrNodeId) >= 0;
};
const __krrMetadataBelongsToRoot = (metadata, target, root) => {
  if (metadata === null || typeof metadata !== "object") return false;
  const hasValidGeometry =
    Array.isArray(metadata.clips) &&
    metadata.clips.every(
      (clip) =>
        Number.isSafeInteger(clip.owner) &&
        Array.isArray(clip.activeAxes) &&
        clip.activeAxes.length === 2 &&
        clip.activeAxes.every((axis) => typeof axis === "boolean") &&
        [clip.x, clip.y, clip.width, clip.height].every(Number.isFinite) &&
        clip.width >= 0 &&
        clip.height >= 0,
    ) &&
    Array.isArray(metadata.fragments) &&
    metadata.fragments.every(
      (fragment) =>
        [fragment.x, fragment.y, fragment.width, fragment.height].every(Number.isFinite) &&
        fragment.width >= 0 &&
        fragment.height >= 0,
    );
  if (!hasValidGeometry || typeof metadata.viewportEscape !== "boolean") return false;
  if (String(metadata.positioningOrigin) === String(root.__krrNodeId)) return true;
  if (metadata.viewportEscape) return false;
  if (metadata.positioning === "in-flow") return true;
  const path = __krrNativeDom("eventPath", target.__krrNodeId);
  if (__krrPathNodeIndex(path, root.__krrNodeId) < 0) return false;
  if (metadata.positioning === "fixed") return false;
  if (
    (metadata.positioning !== "absolute" && metadata.positioning !== "fixed-containing-block") ||
    !Number.isSafeInteger(metadata.containingBlock)
  ) {
    return false;
  }
  const containingBlockIndex = __krrPathNodeIndex(path, metadata.containingBlock);
  const rootIndex = __krrPathNodeIndex(path, root.__krrNodeId);
  return containingBlockIndex >= 0 && rootIndex >= 0 && containingBlockIndex <= rootIndex;
};
const __krrClipsWithinRoot = (metadata, target, root) => {
  if (!metadata || !Array.isArray(metadata.clips)) return [];
  const path = __krrNativeDom("eventPath", target.__krrNodeId);
  const rootIndex = __krrPathNodeIndex(path, root.__krrNodeId);
  if (rootIndex < 0) return null;
  const clipIndexes = metadata.clips.map((clip) => __krrPathNodeIndex(path, clip.owner));
  if (clipIndexes.some((clipIndex) => clipIndex < 0)) return null;
  const rootClipIndex = clipIndexes.indexOf(rootIndex);
  return {
    rootClip: rootClipIndex >= 0 ? metadata.clips[rootClipIndex] : null,
    ancestorClips: metadata.clips.filter((_, index) => clipIndexes[index] < rootIndex),
  };
};
const __krrTargetWithinRoot = (target, root, metadata, clipsAreConsistent) =>
  __krrTargetIsDescendantOfRoot(target, root) &&
  clipsAreConsistent &&
  __krrMetadataBelongsToRoot(metadata, target, root);
const __krrClipRect = (clip) => {
  const { scrollX, scrollY } = __krrLayoutMetrics();
  const left = clip.x - scrollX;
  const top = clip.y - scrollY;
  return {
    x: left,
    y: top,
    width: clip.width,
    height: clip.height,
    top,
    right: left + clip.width,
    bottom: top + clip.height,
    left,
  };
};
