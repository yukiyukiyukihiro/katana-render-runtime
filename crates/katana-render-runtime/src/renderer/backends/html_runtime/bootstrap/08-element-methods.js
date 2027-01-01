const __krrElementPrototype = {
  get hidden() {
    const value = __krrNativeDom("hidden", this.__krrNodeId);
    return value === undefined ? undefined : value === "1";
  },
  set hidden(value) {
    if (value) __krrNativeDom("setAttribute", this.__krrNodeId, "hidden", "");
    else __krrNativeDom("removeAttribute", this.__krrNodeId, "hidden");
  },
  get checked() {
    return __krrNativeDom("getAttribute", this.__krrNodeId, "checked") !== null;
  },
  set checked(value) {
    if (value) __krrNativeDom("setAttribute", this.__krrNodeId, "checked", "");
    else __krrNativeDom("removeAttribute", this.__krrNodeId, "checked");
  },
  get open() {
    return __krrNativeDom("getAttribute", this.__krrNodeId, "open") !== null;
  },
  set open(value) {
    if (value) __krrNativeDom("setAttribute", this.__krrNodeId, "open", "");
    else __krrNativeDom("removeAttribute", this.__krrNodeId, "open");
  },
  get dataset() {
    const nodeId = this.__krrNodeId;
    return new Proxy(
      {},
      {
        get(_target, property) {
          return (
            __krrNativeDom("getAttribute", nodeId, __krrDatasetAttribute(property)) || undefined
          );
        },
        set(_target, property, value) {
          __krrNativeDom("setAttribute", nodeId, __krrDatasetAttribute(property), String(value));
          return true;
        },
      },
    );
  },
  get style() {
    const nodeId = this.__krrNodeId;
    return new Proxy(
      {},
      {
        get(_target, property) {
          return __krrNativeDom("styleGet", nodeId, String(property)) || "";
        },
        set(_target, property, value) {
          __krrNativeDom("styleSet", nodeId, String(property), String(value));
          return true;
        },
      },
    );
  },
  getAttribute(name) {
    return __krrNativeDom("getAttribute", this.__krrNodeId, String(name));
  },
  setAttribute(name, value) {
    const attributeName = String(name);
    const attributeValue = String(value);
    __krrNativeDom("setAttribute", this.__krrNodeId, attributeName, attributeValue);
    const lifecycleEventType = attributeName.toLowerCase().startsWith("on")
      ? __krrNormalizeLifecycleEventType(attributeName.slice(2))
      : null;
    if (__krrIsWindowLoadNode(this.__krrNodeId) && lifecycleEventType === "load")
      __krrInstallBodyLoadHandler(this, attributeValue);
    else if (lifecycleEventType !== null)
      __krrInstallInlineHandler(this, lifecycleEventType, attributeValue);
  },
  removeAttribute(name) {
    const attributeName = String(name);
    const lifecycleEventType = attributeName.toLowerCase().startsWith("on")
      ? __krrNormalizeLifecycleEventType(attributeName.slice(2))
      : null;
    const hadAttribute = __krrNativeDom("getAttribute", this.__krrNodeId, attributeName) !== null;
    __krrNativeDom("removeAttribute", this.__krrNodeId, attributeName);
    if (hadAttribute && lifecycleEventType !== null) {
      if (__krrIsWindowLoadNode(this.__krrNodeId) && lifecycleEventType === "load")
        __krrInstallBodyLoadHandler(this, null);
      else __krrInstallInlineHandler(this, lifecycleEventType, null);
    }
  },
  querySelector(selector) {
    return __krrElement(__krrNativeDom("elementQuerySelector", this.__krrNodeId, String(selector)));
  },
  querySelectorAll(selector) {
    return __krrNativeDom("elementQuerySelectorAll", this.__krrNodeId, String(selector)).map(
      __krrElement,
    );
  },
  appendChild(child) {
    __krrNativeDom("appendChild", this.__krrNodeId, child.__krrNodeId);
    return child;
  },
  append(...children) {
    for (const child of children) {
      if (child && typeof child === "object" && child.__krrNodeId !== undefined) {
        this.appendChild(child);
      } else {
        __krrNativeDom("appendText", this.__krrNodeId, String(child));
      }
    }
  },
  insertAdjacentHTML(position, value) {
    __krrNativeDom("insertAdjacentHTML", this.__krrNodeId, String(position), String(value));
  },
  insertAdjacentText(position, value) {
    __krrNativeDom("insertAdjacentText", this.__krrNodeId, String(position), String(value));
  },
  click() {
    this.dispatchEvent(new Event("click", { bubbles: true, cancelable: true }));
  },
  remove() {
    __krrNativeDom("remove", this.__krrNodeId);
  },
  matches(selector) {
    return __krrNativeDom("closest", this.__krrNodeId, String(selector)) === this.__krrNodeId;
  },
  closest(selector) {
    return __krrElement(__krrNativeDom("closest", this.__krrNodeId, String(selector)));
  },
};
