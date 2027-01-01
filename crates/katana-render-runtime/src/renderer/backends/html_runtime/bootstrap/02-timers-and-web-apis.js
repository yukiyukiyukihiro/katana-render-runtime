const __krrLifecycleCheckpoint = Promise.resolve.bind(Promise);
const __krrTimerQueue = [];
let __krrTimerId = 0;
let __krrTimerClock = 0;
globalThis.setTimeout = (callback, delay = 0, ...args) => {
  if (typeof callback !== "function") throw new TypeError("setTimeout callback must be callable");
  const id = ++__krrTimerId;
  const normalizedDelay = Number.isFinite(Number(delay)) ? Math.max(0, Number(delay)) : 0;
  __krrTimerQueue.push({ id, callback, args, due: __krrTimerClock + normalizedDelay });
  return id;
};
globalThis.clearTimeout = (id) => {
  const index = __krrTimerQueue.findIndex((timer) => timer.id === Number(id));
  if (index >= 0) __krrTimerQueue.splice(index, 1);
};
globalThis.__krrRunTimers = (elapsed = 0) => {
  __krrTimerClock += Math.max(0, Number(elapsed) || 0);
  let index = -1;
  for (let candidate = 0; candidate < __krrTimerQueue.length; candidate += 1) {
    const timer = __krrTimerQueue[candidate];
    if (timer.due > __krrTimerClock) continue;
    const selected = __krrTimerQueue[index];
    if (
      index < 0 ||
      timer.due < selected.due ||
      (timer.due === selected.due && timer.id < selected.id)
    ) {
      index = candidate;
    }
  }
  if (index < 0) return false;
  const [timer] = __krrTimerQueue.splice(index, 1);
  timer.callback(...timer.args);
  return true;
};
class __KrrEvent {
  constructor(...args) {
    if (args.length === 0) throw new TypeError("Event type must be provided");
    const [type, options = {}] = args;
    const normalizedOptions = options ?? {};
    this.type = String(type);
    this.bubbles = Boolean(normalizedOptions.bubbles);
    this.cancelable = Boolean(normalizedOptions.cancelable);
    this.composed = Boolean(normalizedOptions.composed);
    this.defaultPrevented = false;
    this.target = null;
    this.currentTarget = null;
    this.eventPhase = 0;
    this.isTrusted = false;
    this.timeStamp = Date.now();
    this.__krrDispatching = false;
    this.__krrPropagationStopped = false;
    this.__krrImmediatePropagationStopped = false;
    this.__krrPassiveListener = false;
  }
  preventDefault() {
    if (this.cancelable && !this.__krrPassiveListener) this.defaultPrevented = true;
  }
  stopPropagation() {
    this.__krrPropagationStopped = true;
  }
  stopImmediatePropagation() {
    this.__krrPropagationStopped = true;
    this.__krrImmediatePropagationStopped = true;
  }
}
globalThis.Event = __KrrEvent;
class __KrrURLSearchParams {
  constructor(init = "") {
    const source = String(init).replace(/^\?/, "");
    this.__krrEntries = source
      ? source.split("&").map((entry) => {
          const [name, ...rest] = entry.split("=");
          const decode = (value) => decodeURIComponent(String(value).replace(/\+/g, " "));
          return [decode(name), decode(rest.join("="))];
        })
      : [];
  }
  get(name) {
    name = String(name);
    return this.__krrEntries.find(([entry]) => entry === name)?.[1] ?? null;
  }
  getAll(name) {
    name = String(name);
    return this.__krrEntries.filter(([entry]) => entry === name).map(([, value]) => value);
  }
  has(name) {
    name = String(name);
    return this.__krrEntries.some(([entry]) => entry === name);
  }
}
globalThis.URLSearchParams = __KrrURLSearchParams;
globalThis.NodeList = Array;
class __KrrStorage {
  constructor() {
    this.__krrEntries = new Map();
  }
  get length() {
    return this.__krrEntries.size;
  }
  key(index) {
    return Array.from(this.__krrEntries.keys())[Number(index)] ?? null;
  }
  getItem(name) {
    name = String(name);
    return this.__krrEntries.has(name) ? this.__krrEntries.get(name) : null;
  }
  setItem(name, value) {
    this.__krrEntries.set(String(name), String(value));
  }
  removeItem(name) {
    this.__krrEntries.delete(String(name));
  }
  clear() {
    this.__krrEntries.clear();
  }
}
globalThis.Storage = __KrrStorage;
const __krrLocalStorage = new __KrrStorage();
globalThis.localStorage = new Proxy(__krrLocalStorage, {
  get(target, property) {
    if (Reflect.has(target, property)) {
      const value = Reflect.get(target, property, target);
      return typeof value === "function" ? value.bind(target) : value;
    }
    return target.getItem(property) ?? undefined;
  },
  set(target, property, value) {
    target.setItem(property, value);
    return true;
  },
  deleteProperty(target, property) {
    target.removeItem(property);
    return true;
  },
});
Object.assign(__KrrEvent, {
  NONE: 0,
  CAPTURING_PHASE: 1,
  AT_TARGET: 2,
  BUBBLING_PHASE: 3,
});
Object.assign(__KrrEvent.prototype, {
  NONE: 0,
  CAPTURING_PHASE: 1,
  AT_TARGET: 2,
  BUBBLING_PHASE: 3,
});
