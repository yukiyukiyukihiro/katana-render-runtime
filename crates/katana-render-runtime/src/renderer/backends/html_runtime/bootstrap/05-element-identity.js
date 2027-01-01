const __krrDatasetAttribute = (property) =>
  `data-${String(property).replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`)}`;
const __krrClassToken = (token) => {
  token = String(token);
  if (!token || /\s/.test(token)) throw new TypeError("Invalid class token");
  return token;
};
const __krrElements = new Map();
const __krrElementInstances = new WeakSet();
const __krrElementChildrenCollections = new WeakMap();
const __krrIsWindowLoadNode = (nodeId) => {
  const normalizedId = String(nodeId);
  const bodyId = String(__krrNativeDom("querySelector", "body") ?? "");
  return (
    bodyId === normalizedId ||
    (bodyId === "" &&
      String(__krrNativeDom("querySelector", "html > frameset") ?? "") === normalizedId)
  );
};
const __krrInstallBodyLoadHandler = (body, source) => {
  __krrLifecyclePropertyOverrides.get(globalThis)?.delete("load");
  if (source === null || source === undefined) {
    __krrStoreEventHandler(window, "load", null);
    return;
  }
  try {
    const handler = Function("event", String(source));
    __krrStoreEventHandler(window, "load", (event) => handler.call(body, event));
  } catch (_error) {
    __krrStoreEventHandler(window, "load", null);
  }
};
const __krrRouteWindowLoadElement = (element) => {
  if (!element || !__krrIsWindowLoadNode(element.__krrNodeId)) return false;
  const handler = __krrEventHandlers.get(element)?.get("load");
  if (typeof handler === "function") {
    __krrStoreEventHandler(window, "load", (event) => handler.call(element, event));
    __krrStoreEventHandler(element, "load", null);
  }
  return true;
};
const __krrElement = (nodeId) => {
  if (nodeId === null || nodeId === undefined || nodeId === "") return null;
  const normalizedId = String(nodeId);
  const cached = __krrElements.get(normalizedId);
  if (cached) return cached;
  const element = __krrInstallEventTarget(Object.create(__krrElementPrototype));
  Object.defineProperty(element, "__krrNodeId", { value: normalizedId });
  for (const eventType of __krrLifecycleEventTypes) {
    const source = __krrNativeDom("getAttribute", normalizedId, `on${eventType}`);
    if (source !== null) {
      // body.onload は Window の load プロパティと共有する。静的文書では Rust 側が
      // body 開始タグのパーサ位置で導入するため、bootstrap 時には先取りしない。
      if (__krrIsWindowLoadNode(normalizedId) && eventType === "load") continue;
      else __krrInstallInlineHandler(element, eventType, source);
    }
  }
  __krrElements.set(normalizedId, element);
  __krrElementInstances.add(element);
  return element;
};
const __krrElementChildrenIndexedItem = (property, currentNodeIds) => {
  if (typeof property !== "string" || !/^(0|[1-9][0-9]*)$/.test(property)) return undefined;
  const index = Number(property);
  if (!Number.isSafeInteger(index) || index > 0xfffffffe) return undefined;
  const nodeId = currentNodeIds()[index];
  return nodeId === undefined ? undefined : __krrElement(nodeId);
};
