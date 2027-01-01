const __krrInstallEventTarget = (target) => {
  const listeners = new Map();
  __krrEventTargetListeners.set(target, listeners);
  Object.defineProperties(target, {
    addEventListener: {
      configurable: true,
      value(type, callback, options) {
        if (callback === null || callback === undefined) return;
        const callable =
          typeof callback === "function" ||
          (typeof callback === "object" && typeof callback.handleEvent === "function");
        if (!callable)
          throw new TypeError("Event listener must be a function or EventListener object");
        type = String(type);
        const normalized = __krrListenerOptions(options);
        const entries = listeners.get(type) || [];
        if (
          !entries.some(
            (entry) => entry.callback === callback && entry.capture === normalized.capture,
          )
        ) {
          entries.push({
            callback,
            capture: normalized.capture,
            once: normalized.once,
            passive: normalized.passive,
          });
          listeners.set(type, entries);
        }
        __krrSyncEventTarget(target, type, entries);
      },
    },
    removeEventListener: {
      configurable: true,
      value(type, callback, options) {
        const entries = listeners.get(String(type));
        if (!entries) return;
        const { capture } = __krrListenerOptions(options);
        const index = entries.findIndex(
          (entry) => entry.callback === callback && entry.capture === capture,
        );
        if (index >= 0) entries.splice(index, 1);
        __krrSyncEventTarget(target, type, entries);
      },
    },
    dispatchEvent: {
      configurable: true,
      value(event) {
        if (target.__krrNodeId) {
          const dispatched = __krrDispatchElementEvent(target, event);
          return !dispatched.defaultPrevented;
        }
        __krrBeginDispatch(target, event);
        try {
          __krrDispatchTargetPhase(target, event, true, Event.AT_TARGET);
          if (!event.__krrImmediatePropagationStopped)
            __krrDispatchTargetPhase(target, event, false, Event.AT_TARGET);
          __krrThrowDeferredListenerError(event);
          return !event.defaultPrevented;
        } finally {
          __krrEndDispatch(event);
        }
      },
    },
  });
  return target;
};
class __KrrXMLHttpRequest {
  constructor() {
    __krrInstallEventTarget(this);
    this.readyState = 0;
    this.status = 0;
    this.statusText = "";
    this.response = "";
    this.responseText = "";
    this.responseURL = "";
    this.__krrMethod = "";
    this.__krrUrl = "";
  }
  open(method, url) {
    this.__krrMethod = String(method);
    this.__krrUrl = String(url);
    this.readyState = 1;
  }
  send() {
    if (this.readyState !== 1) throw new Error("XMLHttpRequest is not opened");
    const result = JSON.parse(__krrNativeDom("requestText", this.__krrMethod, this.__krrUrl));
    this.status = Number(result.status);
    this.statusText = String(result.statusText);
    this.response = String(result.responseText);
    this.responseText = this.response;
    this.responseURL = this.__krrUrl;
    this.readyState = 4;
    Promise.resolve().then(() => {
      this.dispatchEvent(new Event(result.ok ? "load" : "error"));
    });
  }
}
Object.assign(__KrrXMLHttpRequest, {
  UNSENT: 0,
  OPENED: 1,
  HEADERS_RECEIVED: 2,
  LOADING: 3,
  DONE: 4,
});
Object.assign(__KrrXMLHttpRequest.prototype, {
  UNSENT: 0,
  OPENED: 1,
  HEADERS_RECEIVED: 2,
  LOADING: 3,
  DONE: 4,
});
globalThis.XMLHttpRequest = __KrrXMLHttpRequest;
