const __krrListenerOptions = (options) => ({
  capture: typeof options === "boolean" ? options : Boolean(options?.capture),
  once: Boolean(typeof options === "object" && options?.once),
  passive: Boolean(typeof options === "object" && options?.passive),
});
const __krrEventTargetListeners = new WeakMap();
const __krrEventHandlers = new WeakMap();
const __krrReadyStateTargets = new Set();
let __krrReadyStateAttributeTargetsInitialized = false;
const __krrLifecyclePropertyOverrides = new WeakMap();
const __krrPrevalidatedImageEventAttribute = "data-krr-prevalidated-image-event";
const __krrLifecycleEventTypes = new Set(["load", "error", "readystatechange", "DOMContentLoaded"]);
const __krrNormalizeLifecycleEventType = (type) => {
  const normalized = String(type).toLowerCase();
  if (normalized === "load" || normalized === "error" || normalized === "readystatechange")
    return normalized;
  if (normalized === "domcontentloaded") return "DOMContentLoaded";
  return null;
};
const __krrSyncEventTarget = (target, type, entries) => {
  if (!target.__krrNodeId) return;
  const handler = __krrEventHandlers.get(target)?.get(String(type));
  if (String(type) === "readystatechange") {
    if (entries.length > 0 || typeof handler === "function") __krrReadyStateTargets.add(target);
    else __krrReadyStateTargets.delete(target);
  }
  __krrNativeDom(
    "setEventTarget",
    target.__krrNodeId,
    String(type),
    String(entries.length > 0 || typeof handler === "function"),
  );
};
const __krrStoreEventHandler = (target, type, handler) => {
  let handlers = __krrEventHandlers.get(target);
  if (!handlers) {
    handlers = new Map();
    __krrEventHandlers.set(target, handlers);
  }
  const eventType = String(type);
  if (handler === null || handler === undefined) handlers.delete(eventType);
  else handlers.set(eventType, handler);
  const listeners = __krrEventTargetListeners.get(target) || new Map();
  __krrSyncEventTarget(target, eventType, listeners.get(eventType) || []);
};
const __krrInstallInlineHandler = (target, type, source) => {
  const eventType = __krrNormalizeLifecycleEventType(type);
  if (eventType === null) return;
  __krrLifecyclePropertyOverrides.get(target)?.delete(eventType);
  if (source === null || source === undefined) {
    __krrStoreEventHandler(target, eventType, null);
    return;
  }
  try {
    __krrStoreEventHandler(target, eventType, Function("event", String(source)));
  } catch (_error) {
    __krrStoreEventHandler(target, eventType, null);
  }
};
const __krrInstallLifecycleProperty = (target, type, value) => {
  const eventType = __krrNormalizeLifecycleEventType(type);
  if (eventType === null) return;
  let overrides = __krrLifecyclePropertyOverrides.get(target);
  if (!overrides) {
    overrides = new Set();
    __krrLifecyclePropertyOverrides.set(target, overrides);
  }
  overrides.add(eventType);
  __krrStoreEventHandler(target, eventType, typeof value === "function" ? value : null);
};
const __krrDispatchListenerEntry = (entries, entry, target, event, capture) => {
  if (!entries.includes(entry) || entry.capture !== capture) return true;
  if (entry.once) entries.splice(entries.indexOf(entry), 1);
  event.__krrPassiveListener = entry.passive;
  try {
    if (typeof entry.callback === "function") entry.callback.call(target, event);
    else entry.callback.handleEvent.call(entry.callback, event);
  } catch (error) {
    if (!["readystatechange", "load", "error", "DOMContentLoaded"].includes(String(event.type)))
      throw error;
    if (!event.__krrHasListenerError) {
      event.__krrListenerError = error;
      event.__krrHasListenerError = true;
    }
  } finally {
    event.__krrPassiveListener = false;
  }
  return !event.__krrImmediatePropagationStopped;
};
const __krrDispatchListeners = (listeners, target, event, capture) => {
  const entries = listeners.get(String(event.type)) || [];
  for (const entry of [...entries]) {
    if (!__krrDispatchListenerEntry(entries, entry, target, event, capture)) break;
  }
  __krrSyncEventTarget(target, event.type, entries);
};
const __krrDispatchHandler = (target, event) => {
  if (event.__krrImmediatePropagationStopped) return;
  const eventType = String(event.type);
  const handlers = __krrEventHandlers.get(target);
  const isManagedLifecycleHandler =
    (target === globalThis && eventType === "load") ||
    (target === globalThis.document && eventType === "readystatechange") ||
    (__krrElementInstances.has(target) && __krrLifecycleEventTypes.has(eventType));
  const handler = isManagedLifecycleHandler ? handlers?.get(eventType) : target[`on${eventType}`];
  if (typeof handler !== "function") return;
  const result = handler.call(target, event);
  if (result === false && event.cancelable) event.preventDefault();
};
const __krrBeginDispatch = (target, event) => {
  if (!event || typeof event !== "object" || !event.type) throw new TypeError("Invalid event");
  if (event.__krrDispatching) throw new Error("Event is already being dispatched");
  event.__krrDispatching = true;
  event.__krrPropagationStopped = false;
  event.__krrImmediatePropagationStopped = false;
  event.target = target;
  event.currentTarget = target;
  event.eventPhase = 2;
};
const __krrEndDispatch = (event) => {
  event.currentTarget = null;
  event.eventPhase = 0;
  event.__krrDispatching = false;
};
const __krrDispatchTargetPhase = (target, event, capture, phase, deferListenerError = false) => {
  event.currentTarget = target;
  event.eventPhase = phase;
  const listeners = __krrEventTargetListeners.get(target) || new Map();
  __krrDispatchListeners(listeners, target, event, capture);
  if (!capture) {
    try {
      __krrDispatchHandler(target, event);
    } catch (error) {
      if (!event.__krrHasListenerError) throw error;
    }
    if (event.__krrHasListenerError && !deferListenerError) {
      const error = event.__krrListenerError;
      delete event.__krrListenerError;
      delete event.__krrHasListenerError;
      throw error;
    }
  }
};
