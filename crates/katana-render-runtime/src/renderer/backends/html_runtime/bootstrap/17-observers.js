globalThis.IntersectionObserver = class IntersectionObserver {
  constructor(callback, options = {}) {
    if (typeof callback !== "function") {
      throw new TypeError("IntersectionObserver callback must be a function");
    }
    this.callback = callback;
    const suppliedRoot = options.root;
    const root = suppliedRoot === undefined ? null : suppliedRoot;
    if (root !== null && root !== document && !__krrElementInstances.has(root)) {
      throw new TypeError("IntersectionObserver root must be null, document, or an element");
    }
    this.root = root;
    const rootMargin = String(options.rootMargin === undefined ? "0px" : options.rootMargin);
    this.__krrRootMargin = __krrParseRootMargin(rootMargin);
    if (this.__krrRootMargin === null) {
      throw new SyntaxError(
        "IntersectionObserver rootMargin must use 1 to 4 px or percentage values",
      );
    }
    this.rootMargin = __krrSerializeRootMargin(this.__krrRootMargin);
    this.thresholds = __krrNormalizeThresholds(
      options.threshold === undefined ? 0 : options.threshold,
    );
    this.targets = new Set();
    this.intersections = new Map();
  }
  observe(target) {
    if (!target || target.__krrNodeId === undefined) {
      throw new TypeError("IntersectionObserver target must be an element");
    }
    const wasEmpty = this.targets.size === 0;
    this.targets.add(target);
    if (wasEmpty) __krrIntersectionObservers.add(this);
    if (__krrIntersectionLayoutMetricsReady) this.__krrNotify([target]);
  }
  unobserve(target) {
    this.targets.delete(target);
    this.intersections.delete(target);
    if (this.targets.size === 0) __krrIntersectionObservers.delete(this);
  }
  disconnect() {
    this.targets.clear();
    this.intersections.clear();
    __krrIntersectionObservers.delete(this);
  }
  takeRecords() {
    return [];
  }
  __krrNotify(targets) {
    const entries = targets.map((target) => __krrIntersectionEntry(this, target));
    const changed = entries.filter((entry) => {
      const previous = this.intersections.get(entry.target);
      this.intersections.set(entry.target, entry);
      return (
        previous === undefined ||
        previous.isIntersecting !== entry.isIntersecting ||
        this.thresholds.some(
          (threshold) =>
            entry.intersectionRatio >= threshold !== previous.intersectionRatio >= threshold,
        )
      );
    });
    if (changed.length > 0) this.callback(changed, this);
  }
};
globalThis.__krrRefreshIntersectionObservers = () => {
  globalThis.__krrPrepareIntersectionObservers();
  for (const observer of [...__krrIntersectionObservers]) {
    observer.__krrNotify([...observer.targets]);
  }
};
globalThis.__krrPrepareIntersectionObservers = () => {
  __krrIntersectionLayoutMetricsReady = true;
  return [...__krrIntersectionObservers].some((observer) => observer.targets.size > 0);
};
window.addEventListener("scroll", globalThis.__krrRefreshIntersectionObservers);
globalThis.ResizeObserver = class ResizeObserver {
  constructor(callback) {
    if (typeof callback !== "function")
      throw new TypeError("ResizeObserver callback must be a function");
    this.callback = callback;
    this.targets = new Set();
  }
  observe(target) {
    if (!target || typeof target.getBoundingClientRect !== "function") {
      throw new TypeError("ResizeObserver target must be an element");
    }
    this.targets.add(target);
    __krrResizeObservers.add(this);
  }
  unobserve(target) {
    this.targets.delete(target);
    if (this.targets.size === 0) __krrResizeObservers.delete(this);
  }
  disconnect() {
    this.targets.clear();
    __krrResizeObservers.delete(this);
  }
};
globalThis.__krrPrepareResizeObservers = () =>
  [...__krrResizeObservers].some((observer) => observer.targets.size > 0);
globalThis.__krrRefreshResizeObservers = () => {
  for (const observer of [...__krrResizeObservers]) {
    const entries = [...observer.targets].map((target) => ({
      target,
      contentRect: target.getBoundingClientRect(),
    }));
    if (entries.length > 0) observer.callback(entries, observer);
  }
};
