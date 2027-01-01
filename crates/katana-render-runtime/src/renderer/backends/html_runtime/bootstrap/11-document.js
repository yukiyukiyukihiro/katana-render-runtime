let __krrDocumentReadyState = "loading";
let __krrFocusedNodeId = null;
globalThis.__krrSetFocusedNodeId = (nodeId) => {
  if (nodeId === null) {
    __krrFocusedNodeId = null;
    return;
  }
  if (typeof nodeId !== "string" || !/^(0|[1-9][0-9]*)$/.test(nodeId))
    throw new TypeError("focused DOM node id must be a decimal string or null");
  __krrFocusedNodeId = nodeId;
};
globalThis.document = __krrInstallEventTarget({
  getElementById(id) {
    return __krrElement(__krrNativeDom("getElementById", String(id)));
  },
  querySelector(selector) {
    return __krrElement(__krrNativeDom("querySelector", String(selector)));
  },
  querySelectorAll(selector) {
    return __krrNativeDom("querySelectorAll", String(selector)).map(__krrElement);
  },
  createElement(tag) {
    return __krrElement(__krrNativeDom("createElement", String(tag)));
  },
  get body() {
    return __krrElement(__krrNativeDom("querySelector", "body"));
  },
  get documentElement() {
    return __krrElement(__krrNativeDom("querySelector", "html")) || this.body;
  },
  get activeElement() {
    if (__krrFocusedNodeId === null || __krrNativeDom("isConnected", __krrFocusedNodeId) !== "1") {
      return this.body;
    }
    return __krrElement(__krrFocusedNodeId) || this.body;
  },
  fonts: { ready: Promise.resolve() },
  get location() {
    return globalThis.location;
  },
  get readyState() {
    return __krrDocumentReadyState;
  },
});
const __krrDocumentPrototype = Object.create(Object.getPrototypeOf(globalThis.document));
Object.defineProperty(__krrDocumentPrototype, "onreadystatechange", {
  configurable: true,
  get() {
    return __krrEventHandlers.get(this)?.get("readystatechange") ?? null;
  },
  set(value) {
    __krrInstallLifecycleProperty(this, "readystatechange", value);
  },
});
Object.setPrototypeOf(globalThis.document, __krrDocumentPrototype);
for (const eventType of __krrLifecycleEventTypes) {
  Object.defineProperty(__krrElementPrototype, `on${eventType}`, {
    configurable: true,
    get() {
      if (eventType === "load" && __krrRouteWindowLoadElement(this))
        return __krrEventHandlers.get(window)?.get("load") ?? null;
      return __krrEventHandlers.get(this)?.get(eventType) ?? null;
    },
    set(value) {
      if (eventType === "load" && __krrRouteWindowLoadElement(this)) {
        __krrInstallLifecycleProperty(window, eventType, value);
        return;
      }
      __krrInstallLifecycleProperty(this, eventType, value);
    },
  });
}
globalThis.window = globalThis;
__krrInstallEventTarget(globalThis);
Object.defineProperty(globalThis, "onload", {
  configurable: true,
  get() {
    return __krrEventHandlers.get(globalThis)?.get("load") ?? null;
  },
  set(value) {
    __krrInstallLifecycleProperty(globalThis, "load", value);
  },
});
globalThis.__krrInstallStaticBodyLoadHandler = (parserSource, laterToken = false) => {
  if (laterToken) {
    const nodeId =
      __krrNativeDom("querySelector", "body") ?? __krrNativeDom("querySelector", "html > frameset");
    if (nodeId !== null && __krrNativeDom("getAttribute", nodeId, "onload") === null) {
      __krrNativeDom("setAttribute", nodeId, "onload", parserSource);
      __krrInstallBodyLoadHandler(__krrElement(nodeId), parserSource);
    }
    return;
  }
  const install = (element) => {
    if (parserSource === undefined) {
      __krrInstallBodyLoadHandler(element, element.getAttribute("onload"));
      return;
    }
    const currentSource = __krrNativeDom("getAttribute", element.__krrNodeId, "onload");
    if (currentSource === null) {
      __krrNativeDom("setAttribute", element.__krrNodeId, "onload", parserSource);
      __krrInstallBodyLoadHandler(element, parserSource);
    } else if (currentSource === parserSource) {
      __krrInstallBodyLoadHandler(element, currentSource);
    }
  };
  const body = document.body;
  if (body !== null) {
    install(body);
    return;
  }
  const frameset = document.querySelector("html > frameset");
  if (frameset !== null) install(frameset);
};
const __krrSeedPrevalidatedImageEvents = () => {
  let images;
  try {
    images = document.querySelectorAll("img");
  } catch (_error) {
    return;
  }
  for (const image of images) {
    image.removeAttribute(__krrPrevalidatedImageEventAttribute);
    // HTML属性は文書作成者が指定できるため、検証済み結果の証拠としては使わない。
  }
};
__krrSeedPrevalidatedImageEvents();
