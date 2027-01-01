import type { JsonValue } from "./dynamic-state";
export function inspectDynamicDomBoundary({ state }: { state: string; width: number }): JsonValue {
  if (state !== "expected-state") throw new Error(`Unknown dynamic DOM state: ${state}`);
  const removed = document.querySelector("#old");
  const item = document.querySelector<HTMLParagraphElement>("#root p.ready");
  if (
    removed ||
    !item ||
    item.textContent !== "追加" ||
    item.dataset.state !== "done" ||
    getComputedStyle(item).color !== "rgb(20, 80, 140)" ||
    !item.isConnected
  )
    throw new Error("Dynamic DOM mutation boundary missing");
  return {
    removed: true,
    text: item.textContent,
    state: item.dataset.state,
    color: getComputedStyle(item).color,
  };
}
export function inspectEventsBoundary({ state }: { state: string; width: number }): JsonValue {
  if (state !== "expected-state") throw new Error(`Unknown events state: ${state}`);
  const field = document.querySelector<HTMLInputElement>("#field");
  const result = document.querySelector("#result")?.textContent;
  const key = document.querySelector("#keyboard")?.textContent;
  const expected = "capture>bubble>input>capture>bubble>submit";
  if (field?.value !== "入力" || result !== expected || key !== "Shift")
    throw new Error("Real event delivery boundary missing");
  return { inputValue: field.value, eventOrder: result, key };
}
export function inspectAsyncBoundary({ state }: { state: string; width: number }): JsonValue {
  if (state !== "expected-state") throw new Error(`Unknown async state: ${state}`);
  const output = document.querySelector("#state")?.textContent ?? "";
  const microtask = output.indexOf("microtask");
  const ready = output.indexOf("ready");
  const timer = output.indexOf("timer");
  if (microtask < 0 || ready <= microtask || timer <= ready)
    throw new Error("Microtask, DOMContentLoaded, and timer order boundary missing");
  return { microtaskBeforeReady: true, readyBeforeTimer: true, output };
}
export function inspectObserversBoundary({ state }: { state: string; width: number }): JsonValue {
  if (state !== "expected-state") throw new Error(`Unknown observers state: ${state}`);
  const output = document.querySelector("#state")?.textContent ?? "";
  let callbacks: unknown;
  try {
    callbacks = JSON.parse(output);
  } catch {
    throw new Error("Observer callback log is not valid JSON");
  }
  const observed = document.querySelector("#observed");
  const bounds = observed?.getBoundingClientRect();
  if (
    !Array.isArray(callbacks) ||
    callbacks.join(",") !== "takeRecords,mutation,resize,intersection" ||
    !observed ||
    !bounds ||
    bounds.width <= 0 ||
    bounds.height <= 0
  )
    throw new Error("Mutation, resize, and intersection observer boundary missing");
  return { callbacks, observedWidth: bounds.width, observedHeight: bounds.height };
}
export function inspectDecorationBoundary({ state }: { state: string; width: number }): JsonValue {
  const alert = document.querySelector(".alert");
  const overlay = document.querySelector(".overlay");
  if (!alert || !overlay) throw new Error("Decoration boundary target missing");
  const a = alert.getBoundingClientRect();
  const o = overlay.getBoundingClientRect();
  const overlaps = a.left < o.right && a.right > o.left && a.top < o.bottom && a.bottom > o.top;
  const alertStyle = getComputedStyle(alert);
  const overlayStyle = getComputedStyle(overlay);
  if (!overlaps) throw new Error("decoration paint regions do not overlap");
  if (state === "stacked" && Number(alertStyle.zIndex) <= Number(overlayStyle.zIndex))
    throw new Error("alert stacking order missing");
  if (state === "clipped" && !overlayStyle.clipPath.startsWith("inset("))
    throw new Error("clip-path boundary missing");
  if (state === "translucent" && overlayStyle.opacity !== "0.8")
    throw new Error("translucent opacity boundary missing");
  return {
    overlaps,
    alertZ: Number(alertStyle.zIndex),
    overlayOpacity: Number(overlayStyle.opacity),
    clipPath: overlayStyle.clipPath,
  };
}
export function inspectNavigationBoundary({ state }: { state: string; width: number }): JsonValue {
  const links = document.querySelectorAll(".toc-item[href^='#']").length;
  if (state === "all-toc-links" && links !== 3) throw new Error("TOC inventory is incomplete");
  if (state !== "all-toc-links") {
    const destination = state === "top" ? "a" : state === "middle" ? "b" : "c";
    const target = document.querySelector(`#${destination}`);
    if (
      location.hash !== `#${destination}` ||
      !target ||
      target.getBoundingClientRect().height <= 0
    )
      throw new Error("authored TOC navigation did not settle at its destination");
  }
  return { hash: location.hash, scrollY: window.scrollY, allLinks: links };
}
export function inspectInputBoundary({ state }: { state: string; width: number }): JsonValue {
  const summary = JSON.parse(document.querySelector("#state-summary")?.textContent ?? "{}");
  if (state === "filled" && summary.name !== "架空の名称")
    throw new Error("input operation did not fill authored value");
  if (state === "selected" && summary.tab !== "advanced")
    throw new Error("tab operation did not select advanced tab");
  if (state === "expanded" && summary.expanded !== true)
    throw new Error("accordion operation did not expand");
  if (state === "disabled" && summary.disabled !== true)
    throw new Error("disabled control boundary missing");
  if (state === "focus-visible" && document.activeElement?.id !== "name")
    throw new Error("Tab operation did not focus the name input");
  return summary;
}
