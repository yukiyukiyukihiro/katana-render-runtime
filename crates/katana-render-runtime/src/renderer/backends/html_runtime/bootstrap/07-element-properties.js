const __krrElementPrototype = {
  getBoundingClientRect() {
    return JSON.parse(__krrNativeDom("boundingClientRect", this.__krrNodeId));
  },
  get contentDocument() {
    return this.getAttribute("data-krr-local-frame") !== null ? document : null;
  },
  get onclick() {
    return __krrEventHandlers.get(this)?.get("click") ?? null;
  },
  set onclick(value) {
    let handlers = __krrEventHandlers.get(this);
    if (!handlers) {
      handlers = new Map();
      __krrEventHandlers.set(this, handlers);
    }
    if (value === null || value === undefined) handlers.delete("click");
    else handlers.set("click", value);
    const listeners = __krrEventTargetListeners.get(this) || new Map();
    __krrSyncEventTarget(this, "click", listeners.get("click") || []);
  },
  get textContent() {
    return __krrNativeDom("textContent", this.__krrNodeId);
  },
  set textContent(value) {
    __krrNativeDom("setTextContent", this.__krrNodeId, String(value));
  },
  get innerHTML() {
    return __krrNativeDom("innerHTML", this.__krrNodeId);
  },
  set innerHTML(value) {
    __krrNativeDom("setInnerHTML", this.__krrNodeId, String(value));
  },
  get outerHTML() {
    return __krrNativeDom("outerHTML", this.__krrNodeId);
  },
  get firstElementChild() {
    return __krrElement(__krrNativeDom("firstElementChild", this.__krrNodeId));
  },
  get lastElementChild() {
    return __krrElement(__krrNativeDom("lastElementChild", this.__krrNodeId));
  },
  get children() {
    return __krrElementChildren(this);
  },
  get className() {
    return __krrNativeDom("getAttribute", this.__krrNodeId, "class") || "";
  },
  set className(value) {
    __krrNativeDom("setAttribute", this.__krrNodeId, "class", String(value));
  },
  get classList() {
    const read = () => new Set(this.className.split(/\s+/).filter(Boolean));
    const write = (tokens) => {
      const value = Array.from(tokens).join(" ");
      if (value) this.className = value;
      else this.removeAttribute("class");
    };
    return {
      add(...values) {
        const tokens = read();
        for (const value of values) tokens.add(__krrClassToken(value));
        write(tokens);
      },
      remove(...values) {
        const tokens = read();
        for (const value of values) tokens.delete(__krrClassToken(value));
        write(tokens);
      },
      contains(value) {
        return read().has(__krrClassToken(value));
      },
      toggle(value, force) {
        const token = __krrClassToken(value);
        const tokens = read();
        const enabled = force === undefined ? !tokens.has(token) : Boolean(force);
        if (enabled) tokens.add(token);
        else tokens.delete(token);
        write(tokens);
        return enabled;
      },
    };
  },
  get id() {
    return __krrNativeDom("getAttribute", this.__krrNodeId, "id") || "";
  },
  get tagName() {
    return __krrNativeDom("tagName", this.__krrNodeId) || "";
  },
  set id(value) {
    __krrNativeDom("setAttribute", this.__krrNodeId, "id", String(value));
  },
  get href() {
    return __krrNativeDom("getAttribute", this.__krrNodeId, "href") || "";
  },
  get hash() {
    const tagName = this.tagName;
    if (tagName !== "A" && tagName !== "AREA") return undefined;
    return __krrNativeDom("anchorHash", this.__krrNodeId, globalThis.location.href);
  },
  set href(value) {
    __krrNativeDom("setAttribute", this.__krrNodeId, "href", String(value));
  },
  get src() {
    return __krrNativeDom("getAttribute", this.__krrNodeId, "src") || "";
  },
  set src(value) {
    this.setAttribute("src", String(value));
  },
  get value() {
    return __krrNativeDom("value", this.__krrNodeId);
  },
  set value(value) {
    const nodeId = this.__krrNodeId;
    const tagName = __krrNativeDom("tagName", nodeId);
    if (tagName === "SELECT") {
      __krrNativeDom("setSelectValue", nodeId, String(value));
    } else if (tagName === "TEXTAREA") {
      __krrNativeDom("setTextControlValue", nodeId, String(value));
    } else {
      __krrNativeDom("setAttribute", nodeId, "value", String(value));
    }
  },
};
