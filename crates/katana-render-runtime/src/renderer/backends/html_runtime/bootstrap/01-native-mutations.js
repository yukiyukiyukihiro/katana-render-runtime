const __krrNativeDomRaw = globalThis.__krr_dom;
const __krrNativeBridgeErrorName = "KrrNativeDomError";
let __krrNativeDomBridgeFailed = false;
let __krrHasMutationObservers = false;
const __krrCallNativeDomRaw = (...args) => {
  __krrNativeDomBridgeFailed = false;
  try {
    return __krrNativeDomRaw(...args);
  } catch (error) {
    if (error?.name !== __krrNativeBridgeErrorName) throw error;
    __krrNativeDomBridgeFailed = true;
    return undefined;
  }
};
const __krrMutationTypeForOperation = (operation) => {
  switch (operation) {
    case "setAttribute":
    case "removeAttribute":
    case "styleSet":
      return "attributes";
    case "appendChild":
    case "appendText":
    case "insertAdjacentHTML":
    case "insertAdjacentText":
    case "remove":
    case "setTextContent":
    case "setInnerHTML":
      return "childList";
    default:
      return null;
  }
};
const __krrCaptureMutationPath = (nodeId) => {
  const path = __krrCallNativeDomRaw("eventPath", nodeId);
  if (__krrNativeDomBridgeFailed || !Array.isArray(path) || path.length === 0) return null;
  return path.map(String);
};
const __krrIsAdjacentSiblingInsertion = (operation, position) =>
  (operation === "insertAdjacentHTML" || operation === "insertAdjacentText") &&
  (position === "beforebegin" || position === "afterend");
const __krrMutationAttributeName = (args, operation, mutationType) => {
  if (mutationType !== "attributes") return null;
  if (operation === "styleSet") return "style";
  return typeof args[2] === "string"
    ? args[2].trim().replace(/[A-Z]/g, (letter) => letter.toLowerCase())
    : null;
};
const __krrMutationRecord = (mutationType, operation, nodeId, path, position, attributeName) => {
  const useParent = operation === "remove" || __krrIsAdjacentSiblingInsertion(operation, position);
  return {
    type: mutationType,
    target: useParent ? (path[1] ?? nodeId) : nodeId,
    path: useParent ? path.slice(1) : path,
    attributeName,
  };
};
let __krrQueueMutation = () => {};
const __krrDispatchNativeMutation = (args, operation, mutationType) => {
  if (!__krrHasMutationObservers) return __krrCallNativeDomRaw(...args);

  const nodeId = args[1];
  if (typeof nodeId !== "string") return __krrCallNativeDomRaw(...args);
  const attributeName = __krrMutationAttributeName(args, operation, mutationType);
  const adjacentPosition =
    operation === "insertAdjacentHTML" || operation === "insertAdjacentText" ? args[2] : "";
  const previousPath = __krrCaptureMutationPath(nodeId);
  if (!previousPath) return undefined;
  const result = __krrCallNativeDomRaw(...args);
  if (__krrNativeDomBridgeFailed) return undefined;
  if (mutationType === "attributes" && attributeName === null) return result;
  __krrQueueMutation(
    __krrMutationRecord(
      mutationType,
      operation,
      nodeId,
      previousPath,
      adjacentPosition,
      attributeName,
    ),
  );
  return result;
};
const __krrNativeDom = (...args) => {
  const operation = typeof args[0] === "string" ? args[0] : String(args[0]);
  const mutationType = __krrMutationTypeForOperation(operation);
  if (!mutationType) return __krrCallNativeDomRaw(...args);
  return __krrDispatchNativeMutation(args, operation, mutationType);
};
