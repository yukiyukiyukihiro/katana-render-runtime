const __krrIntersectionEntry = (observer, target) => {
  const elementRoot = observer.root && observer.root !== document ? observer.root : null;
  const targetBox = __krrObservedElementBox(target);
  const boundingClientRect = targetBox.boundingClientRect;
  const requestedRootClipData = elementRoot
    ? __krrClipsWithinRoot(targetBox.metadata, target, elementRoot)
    : { rootClip: null, ancestorClips: targetBox.metadata?.clips ?? [] };
  const rootClips = requestedRootClipData?.ancestorClips ?? [];
  const rootBox = elementRoot ? __krrObservedElementBox(elementRoot) : null;
  const rootOverflowClip = __krrRootOverflowClip(rootBox?.metadata);
  const targetWithinRoot =
    !elementRoot ||
    __krrTargetWithinRoot(target, elementRoot, targetBox.metadata, requestedRootClipData !== null);
  const rootBaseBounds = __krrElementRootBaseBounds(
    elementRoot,
    rootBox?.metadata,
    Boolean(rootOverflowClip),
  );
  const rootBounds = __krrExpandRootBounds(rootBaseBounds, observer.__krrRootMargin);
  const targetFragments = [boundingClientRect];
  const clippedRoot = __krrClippedRootBounds(rootBounds, rootClips);
  const rootShape = __krrExpandedRootClip(
    rootOverflowClip,
    rootBaseBounds,
    observer.__krrRootMargin,
  );
  const clipShapes = rootShape ? [...rootClips, rootShape] : rootClips;
  const clippedFragments = targetWithinRoot
    ? targetFragments.map((fragment) => __krrClipFragment(fragment, rootBounds, clipShapes))
    : [];
  const intersectionFragments = clippedFragments.map((fragment) => fragment.rect);
  const positiveIntersectionFragments = intersectionFragments.filter(
    (rect) => rect.width > 0 && rect.height > 0,
  );
  const edgeAdjacentIntersectionFragments = intersectionFragments.filter(
    (_, index) => !clippedRoot.separated && clippedFragments[index].polygon.length > 0,
  );
  const intersectionRect = __krrBoundingIntersectionRect(
    positiveIntersectionFragments.length > 0
      ? positiveIntersectionFragments
      : edgeAdjacentIntersectionFragments,
  );
  const targetArea = boundingClientRect.width * boundingClientRect.height;
  const intersectionArea = intersectionRect.width * intersectionRect.height;
  const isIntersecting =
    targetWithinRoot &&
    targetBox.isPresent &&
    intersectionFragments.some(
      (rect, index) =>
        (rect.width > 0 && rect.height > 0) ||
        (!clippedRoot.separated && clippedFragments[index].polygon.length > 0),
    );
  const intersectionRatio =
    targetWithinRoot && targetBox.isPresent && targetArea > 0
      ? intersectionArea / targetArea
      : isIntersecting
        ? 1
        : 0;
  return {
    target,
    isIntersecting,
    intersectionRatio,
    boundingClientRect,
    intersectionRect,
    rootBounds,
    time: Date.now(),
  };
};
const __krrParseRootMargin = (value) => {
  const parts = String(value).trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) parts.push("0px");
  if (parts.length > 4) return null;
  const parsed = parts.map((part) => {
    const match = part.match(/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(px|%)$/);
    if (!match) return null;
    const amount = Number(part.slice(0, -match[1].length));
    return Number.isFinite(amount) ? { amount, unit: match[1] } : null;
  });
  if (parsed.some((part) => part === null)) return null;
  const [top, right = top, bottom = top, left = right] = parsed;
  return [top, right, bottom, left];
};
const __krrThresholdValues = (value) => {
  if (value === null || (typeof value !== "object" && typeof value !== "function")) {
    return [value];
  }
  const iterator = value[Symbol.iterator];
  if (iterator === null || iterator === undefined) return [value];
  if (typeof iterator !== "function") {
    throw new TypeError("IntersectionObserver threshold iterator must be callable");
  }
  return Array.from({ [Symbol.iterator]: () => iterator.call(value) });
};
const __krrNormalizeThresholds = (value) => {
  const values = __krrThresholdValues(value);
  const thresholds = values.map((threshold) => {
    const number = +threshold;
    if (!Number.isFinite(number)) {
      throw new TypeError("IntersectionObserver threshold must be a finite number");
    }
    if (number < 0 || number > 1) {
      throw new RangeError("IntersectionObserver threshold must be between 0 and 1");
    }
    return number;
  });
  thresholds.sort((first, second) => first - second);
  return thresholds.length === 0 ? [0] : thresholds;
};
const __krrSerializeRootMargin = (margins) =>
  margins.map((margin) => `${margin.amount}${margin.unit}`).join(" ");
const __krrExpandRootBounds = (root, margins) => {
  const [topOffset, rightOffset, bottomOffset, leftOffset] = __krrRootMarginOffsets(root, margins);
  return {
    x: root.left - leftOffset,
    y: root.top - topOffset,
    width: root.width + leftOffset + rightOffset,
    height: root.height + topOffset + bottomOffset,
    top: root.top - topOffset,
    right: root.right + rightOffset,
    bottom: root.bottom + bottomOffset,
    left: root.left - leftOffset,
  };
};
