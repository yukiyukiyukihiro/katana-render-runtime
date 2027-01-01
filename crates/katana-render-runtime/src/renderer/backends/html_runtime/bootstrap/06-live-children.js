const __krrElementChildren = (element) => {
  const existing = __krrElementChildrenCollections.get(element);
  if (existing) return existing.collection;

  const state = { revision: null, nodeIds: [], collection: null };
  const currentNodeIds = () => {
    const revision = __krrNativeDom("treeRevision");
    if (revision !== state.revision) {
      state.nodeIds = __krrNativeDom("elementChildren", element.__krrNodeId);
      state.revision = revision;
    }
    return state.nodeIds;
  };
  const item = (index) => {
    const numericIndex = Number(index);
    const normalizedIndex = Number.isFinite(numericIndex) ? Math.trunc(numericIndex) >>> 0 : 0;
    const nodeId = currentNodeIds()[normalizedIndex];
    return nodeId === undefined ? null : __krrElement(nodeId);
  };
  const namedItem = (name) => {
    const key = String(name);
    if (key === "") return null;
    const nodeId = findNamedNodeId(key);
    return nodeId === undefined ? null : __krrElement(nodeId);
  };
  const findNamedNodeId = (key) => {
    if (key === "") return undefined;
    const nodeIds = currentNodeIds();
    // WHY: Chrome の HTMLCollection は name 一致より全体の id 一致を優先する。
    for (const nodeId of nodeIds) {
      const child = __krrElement(nodeId);
      if (child.id === key) return nodeId;
    }
    for (const nodeId of nodeIds) {
      const child = __krrElement(nodeId);
      if (child.getAttribute("name") === key) return nodeId;
    }
    return undefined;
  };
  const namedProperties = () => {
    const properties = new Set();
    for (const nodeId of currentNodeIds()) {
      const child = __krrElement(nodeId);
      if (child.id !== "") properties.add(child.id);
      const name = child.getAttribute("name");
      if (name !== null && name !== "") properties.add(name);
    }
    return properties;
  };
  const indexedNodeId = (property) => {
    if (typeof property !== "string" || !/^(0|[1-9][0-9]*)$/.test(property)) return undefined;
    const index = Number(property);
    if (!Number.isSafeInteger(index) || index > 0xfffffffe) return undefined;
    return currentNodeIds()[index];
  };
  const iterator = () => {
    let index = 0;
    let finished = false;
    const iteratorState = {
      next() {
        if (finished) return { done: true, value: undefined };
        const nodeIds = currentNodeIds();
        if (index >= nodeIds.length) {
          finished = true;
          return { done: true, value: undefined };
        }
        return { done: false, value: __krrElement(nodeIds[index++]) };
      },
      [Symbol.iterator]() {
        return this;
      },
    };
    return iteratorState;
  };
  const target = Object.create(null);
  const collectionMethods = new Set(["length", "item", "namedItem"]);
  const builtinProperty = (property) => {
    if (property === "length") return currentNodeIds().length;
    if (property === "item") return item;
    if (property === "namedItem") return namedItem;
    if (property === Symbol.iterator) return iterator;
    if (property === Symbol.toStringTag) return "HTMLCollection";
    return undefined;
  };
  const readProperty = (property) => {
    const builtin = builtinProperty(property);
    if (builtin !== undefined) return builtin;
    if (Reflect.has(target, property)) return Reflect.get(target, property);
    const nodeId = indexedNodeId(property);
    if (nodeId !== undefined) return __krrElement(nodeId);
    if (typeof property !== "string") return undefined;
    const namedNodeId = findNamedNodeId(property);
    return namedNodeId === undefined ? undefined : __krrElement(namedNodeId);
  };
  const collection = new Proxy(target, {
    get(_target, property) {
      return readProperty(property);
    },
    has(_target, property) {
      if (
        collectionMethods.has(property) ||
        property === Symbol.iterator ||
        property === Symbol.toStringTag
      )
        return true;
      if (Reflect.has(target, property)) return true;
      if (indexedNodeId(property) !== undefined) return true;
      return typeof property === "string" && findNamedNodeId(property) !== undefined;
    },
    ownKeys() {
      const nodeIds = currentNodeIds();
      const keys = nodeIds.map((_nodeId, index) => String(index));
      for (const property of namedProperties()) {
        if (!keys.includes(property)) keys.push(property);
      }
      for (const property of Reflect.ownKeys(target)) {
        if (!keys.includes(property)) keys.push(property);
      }
      return keys;
    },
    getOwnPropertyDescriptor(_target, property) {
      if (Reflect.has(target, property)) return Reflect.getOwnPropertyDescriptor(target, property);
      const nodeId = indexedNodeId(property);
      if (nodeId !== undefined) {
        return {
          value: __krrElement(nodeId),
          writable: false,
          enumerable: true,
          configurable: true,
        };
      }
      if (typeof property === "string") {
        const nodeId = findNamedNodeId(property);
        if (nodeId !== undefined) {
          return {
            value: __krrElement(nodeId),
            writable: false,
            enumerable: false,
            configurable: true,
          };
        }
      }
      return undefined;
    },
    set(_target, property, value) {
      if (collectionMethods.has(property) || indexedNodeId(property) !== undefined) return false;
      if (typeof property === "string" && findNamedNodeId(property) !== undefined) return false;
      return Reflect.set(target, property, value);
    },
    defineProperty(_target, property, descriptor) {
      if (collectionMethods.has(property) || indexedNodeId(property) !== undefined) return false;
      if (typeof property === "string" && findNamedNodeId(property) !== undefined) return false;
      return Reflect.defineProperty(target, property, descriptor);
    },
    deleteProperty(_target, property) {
      if (indexedNodeId(property) !== undefined) return false;
      if (typeof property === "string" && findNamedNodeId(property) !== undefined) return false;
      return Reflect.deleteProperty(target, property);
    },
  });
  state.collection = collection;
  __krrElementChildrenCollections.set(element, state);
  return state.collection;
};
