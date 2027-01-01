const __krrDispatchDocumentReadyStateChange = () => {
  // document handler の例外は、同じ state transition の要素通知を中断させない。
  try {
    document.dispatchEvent(new Event("readystatechange"));
  } catch (_error) {}
};
const __krrInitializeReadyStateAttributeTargets = () => {
  if (__krrReadyStateAttributeTargetsInitialized) return;
  __krrReadyStateAttributeTargetsInitialized = true;
  for (const element of document.querySelectorAll("[onreadystatechange]")) {
    __krrElement(element.__krrNodeId);
  }
};
const __krrDispatchElementReadyStateChange = () => {
  __krrInitializeReadyStateAttributeTargets();
  const orderedTargets = document.querySelectorAll("[onreadystatechange]");
  const dispatchedTargets = new Set();
  for (const element of [...orderedTargets, ...__krrReadyStateTargets]) {
    if (dispatchedTargets.has(element)) continue;
    dispatchedTargets.add(element);
    const handler = __krrEventHandlers.get(element)?.get("readystatechange");
    const listeners = __krrEventTargetListeners.get(element)?.get("readystatechange");
    if (typeof handler === "function" || (listeners?.length ?? 0) > 0) {
      // 個々の要素 handler の例外は、後続要素と window.load を中断させない。
      try {
        element.dispatchEvent(new Event("readystatechange"));
      } catch (_error) {}
    }
  }
};
globalThis.__krrDispatchDocumentContentLoaded = () => {
  __krrDocumentReadyState = "interactive";
  __krrDispatchDocumentReadyStateChange();
  __krrDispatchElementReadyStateChange();
  document.dispatchEvent(new Event("DOMContentLoaded"));
};
