const __krrMutationObservers = new Set();
let __krrMutationDeliveryScheduled = false;
const __krrDeliverMutations = () => {
  __krrMutationDeliveryScheduled = false;
  for (const observer of [...__krrMutationObservers]) {
    if (observer.__krrRecords.length === 0) continue;
    const records = observer.__krrRecords.splice(0);
    observer.__krrCallback(records, observer);
  }
};
const __krrRecordMutation = (observer, mutation) => {
  const normalizedId = String(mutation.target);
  const path = mutation.path.map(String);
  const registration = observer.__krrRegistrations.find((candidate) => {
    const observed = String(candidate.target.__krrNodeId);
    const inScope =
      normalizedId === observed || (candidate.options.subtree && path.includes(observed));
    if (!inScope || !candidate.options[mutation.type]) return false;
    return (
      mutation.type !== "attributes" ||
      candidate.options.attributeFilter === null ||
      candidate.options.attributeFilter.includes(mutation.attributeName)
    );
  });
  if (!registration) return;
  const record = { type: mutation.type, target: __krrElement(normalizedId) };
  if (mutation.type === "attributes") record.attributeName = mutation.attributeName;
  observer.__krrRecords.push(record);
};
__krrQueueMutation = (mutation) => {
  for (const observer of __krrMutationObservers) __krrRecordMutation(observer, mutation);
  if (__krrMutationObservers.size > 0 && !__krrMutationDeliveryScheduled) {
    __krrMutationDeliveryScheduled = true;
    Promise.resolve().then(__krrDeliverMutations);
  }
};
globalThis.MutationObserver = class MutationObserver {
  constructor(callback) {
    if (typeof callback !== "function")
      throw new TypeError("MutationObserver callback must be a function");
    this.__krrCallback = callback;
    this.__krrRecords = [];
    this.__krrRegistrations = [];
  }
  observe(target, options = {}) {
    if (!target || target.__krrNodeId === undefined)
      throw new TypeError("MutationObserver target must be an element");
    const attributeFilter = Array.isArray(options.attributeFilter)
      ? options.attributeFilter.map(String)
      : null;
    if (options.attributes === false && attributeFilter !== null)
      throw new TypeError("attributeFilter requires attributes to be enabled");
    const normalizedOptions = {
      childList: Boolean(options.childList),
      attributes: Boolean(options.attributes || attributeFilter !== null),
      subtree: Boolean(options.subtree),
      attributeFilter,
    };
    if (!normalizedOptions.childList && !normalizedOptions.attributes)
      throw new TypeError("MutationObserver options need childList or attributes");
    const registration = {
      target,
      options: normalizedOptions,
    };
    const existingIndex = this.__krrRegistrations.findIndex(
      (candidate) => String(candidate.target.__krrNodeId) === String(target.__krrNodeId),
    );
    if (existingIndex < 0) this.__krrRegistrations.push(registration);
    else this.__krrRegistrations[existingIndex] = registration;
    __krrMutationObservers.add(this);
    __krrHasMutationObservers = true;
  }
  disconnect() {
    this.__krrRegistrations = [];
    this.__krrRecords = [];
    __krrMutationObservers.delete(this);
    __krrHasMutationObservers = __krrMutationObservers.size > 0;
  }
  takeRecords() {
    return this.__krrRecords.splice(0);
  }
};
