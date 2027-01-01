const __krrInlineHandler = (target, event) => {
  if (
    __krrLifecycleEventTypes.has(String(event.type)) &&
    (typeof target[`on${event.type}`] === "function" ||
      __krrLifecyclePropertyOverrides.get(target)?.has(String(event.type)))
  ) {
    return;
  }
  const source = target.getAttribute?.(`on${event.type}`);
  if (!source) return;
  let handler;
  try {
    handler = Function("event", source);
  } catch (_error) {
    return;
  }
  const result = handler.call(target, event);
  if (result === false && event.cancelable) event.preventDefault();
};
const __krrDispatchElementPhase = (target, event, capture, phase) => {
  __krrDispatchTargetPhase(target, event, capture, phase, true);
  if (!capture && !event.__krrImmediatePropagationStopped) {
    try {
      __krrInlineHandler(target, event);
    } catch (error) {
      if (!event.__krrHasListenerError) throw error;
    }
    if (event.__krrHasListenerError) {
      const error = event.__krrListenerError;
      delete event.__krrListenerError;
      delete event.__krrHasListenerError;
      throw error;
    }
  }
};
const __krrThrowDeferredListenerError = (event) => {
  if (!event.__krrHasListenerError) return;
  const error = event.__krrListenerError;
  delete event.__krrListenerError;
  delete event.__krrHasListenerError;
  throw error;
};
const __krrDispatchCapture = (event, ancestors) => {
  const captures = [window, document, ...ancestors.slice().reverse()];
  for (const currentTarget of captures) {
    __krrDispatchElementPhase(currentTarget, event, true, Event.CAPTURING_PHASE);
    if (event.__krrPropagationStopped) break;
  }
};
const __krrDispatchTarget = (target, event) => {
  if (event.__krrPropagationStopped) return;
  __krrDispatchElementPhase(target, event, true, Event.AT_TARGET);
  if (!event.__krrImmediatePropagationStopped)
    __krrDispatchElementPhase(target, event, false, Event.AT_TARGET);
};
const __krrDispatchBubble = (event, ancestors) => {
  if (!event.bubbles || event.__krrPropagationStopped) return;
  for (const currentTarget of [...ancestors, document, window]) {
    __krrDispatchElementPhase(currentTarget, event, false, Event.BUBBLING_PHASE);
    if (event.__krrPropagationStopped) break;
  }
};
const __krrDispatchDefaultAction = (target, event) => {
  if (String(event.type) !== "click" || event.defaultPrevented) return;
  const submitter = target.closest?.("button") || target.closest?.("input");
  if (!submitter || submitter.getAttribute?.("disabled") !== null) return;
  const tagName = String(submitter.tagName || "").toLowerCase();
  const type = String(
    submitter.getAttribute?.("type") || (tagName === "button" ? "submit" : "text"),
  ).toLowerCase();
  if ((tagName !== "button" && tagName !== "input") || type !== "submit") return;
  const form = submitter.closest("form");
  if (!form) return;
  const submitEvent = new Event("submit", { bubbles: true, cancelable: true });
  submitEvent.submitter = submitter;
  form.dispatchEvent(submitEvent);
};
const __krrDispatchElementEvent = (target, event) => {
  __krrBeginDispatch(target, event);
  try {
    const nodeIds = __krrNativeDom("eventPath", target.__krrNodeId);
    if (!Array.isArray(nodeIds)) return event;
    const path = nodeIds.map(__krrElement);
    const ancestors = path.slice(1);
    __krrDispatchCapture(event, ancestors);
    __krrDispatchTarget(target, event);
    __krrDispatchBubble(event, ancestors);
    __krrThrowDeferredListenerError(event);
    __krrDispatchDefaultAction(target, event);
    return event;
  } finally {
    __krrEndDispatch(event);
  }
};
globalThis.__krrDispatchHostEvent = (nodeId, type, key, bubbles, cancelable) => {
  const event = new Event(type, { bubbles, cancelable });
  if (key !== null && key !== undefined) event.key = String(key);
  return __krrDispatchElementEvent(__krrElement(nodeId), event);
};
