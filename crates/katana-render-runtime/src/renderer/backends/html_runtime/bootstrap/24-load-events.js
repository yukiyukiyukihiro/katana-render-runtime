const __krrImageLoadEventType = (_image, source) => {
  if (typeof source !== "string" || source.slice(0, "data:".length).toLowerCase() !== "data:")
    return "error";
  const separator = source.indexOf(",");
  if (separator < 0) return "error";
  const metadata = source.slice("data:".length, separator);
  const mediaType = metadata.split(";", 1)[0].trim().toLowerCase();
  if (!mediaType.startsWith("image/")) return "error";
  // GIF/JPEG/PNG/WebP/SVGは、static/interactiveで共通のRust完全デコーダへ委譲する。
  if (["image/gif", "image/jpeg", "image/png", "image/svg+xml", "image/webp"].includes(mediaType))
    return __krrNativeDom("validateImageDataUrl", source) === "load" ? "load" : "error";
  // 未対応の画像形式は、payloadをJSのnumber配列へ変換せず即時に拒否する。
  return "error";
};

const __krrDispatchImageLoad = async (image) => {
  let source = image.getAttribute("src");
  let lastDispatchedSource = null;
  // load/error handlerによるsrc差替えを再試行し、相互差替えでも有限回で打ち切る。
  for (let attempt = 0; source !== null && attempt < 8; attempt += 1) {
    const eventType = __krrImageLoadEventType(image, source);
    lastDispatchedSource = source;
    try {
      image.dispatchEvent(new Event(eventType));
    } catch (_error) {}
    await __krrLifecycleCheckpoint();
    const replacement = image.getAttribute("src");
    if (replacement === source) return lastDispatchedSource;
    source = replacement;
  }
  return lastDispatchedSource;
};

const __krrDispatchPendingImages = async (document, state = {}) => {
  const dispatchedImageSources = state.dispatchedImageSources || new Map();
  state.dispatchedImageSources = dispatchedImageSources;
  const maxImageDispatches = 1024;
  const maxImageRescans = 8;
  let emptyRescanCount = 0;
  let imageDispatches = state.imageDispatches || 0;
  let dispatched = false;
  for (
    let rescan = 0;
    rescan < maxImageRescans && emptyRescanCount < 2 && imageDispatches < maxImageDispatches;
    rescan += 1
  ) {
    let foundImage = false;
    for (const image of document.querySelectorAll("img")) {
      const source = image.getAttribute("src");
      if (dispatchedImageSources.get(image) === source) continue;
      foundImage = true;
      dispatched = true;
      const dispatchedSource = await __krrDispatchImageLoad(image);
      // 実dispatch済みsourceだけを記録し、上限時の差替え先は次のscanで評価する。
      dispatchedImageSources.set(image, dispatchedSource);
      await __krrLifecycleCheckpoint();
      // microtaskでsrcが差し替えられた場合は、次のscanで新しい値を再評価する。
      imageDispatches += 1;
      state.imageDispatches = imageDispatches;
      if (imageDispatches >= maxImageDispatches) {
        await __krrLifecycleCheckpoint();
        return dispatched;
      }
    }
    await __krrLifecycleCheckpoint();
    emptyRescanCount = foundImage ? 0 : emptyRescanCount + 1;
  }
  return dispatched;
};

const __krrDispatchLocalFrame = (frame) => {
  try {
    frame.dispatchEvent(new Event("load"));
  } catch (_error) {}
};

const __krrDispatchPendingLocalFrames = async (document, state = {}) => {
  const dispatchedFrames = state.dispatchedFrames || new Set();
  state.dispatchedFrames = dispatchedFrames;
  const maxFrameDispatches = 1024;
  const maxFrameRescans = 8;
  let emptyFrameRescanCount = 0;
  let frameDispatches = state.frameDispatches || 0;
  let dispatched = false;
  for (
    let rescan = 0;
    rescan < maxFrameRescans && emptyFrameRescanCount < 2 && frameDispatches < maxFrameDispatches;
    rescan += 1
  ) {
    let foundFrame = false;
    for (const frame of document.querySelectorAll("iframe")) {
      if (!frame.contentDocument || dispatchedFrames.has(frame)) continue;
      foundFrame = true;
      dispatched = true;
      dispatchedFrames.add(frame);
      __krrDispatchLocalFrame(frame);
      await __krrLifecycleCheckpoint();
      frameDispatches += 1;
      state.frameDispatches = frameDispatches;
      if (frameDispatches >= maxFrameDispatches) break;
    }
    await __krrLifecycleCheckpoint();
    emptyFrameRescanCount = foundFrame ? 0 : emptyFrameRescanCount + 1;
  }
  return dispatched;
};

globalThis.__krrDispatchWindowLoad = async () => {
  const body = document.body;
  if (body !== null) __krrRouteWindowLoadElement(body);
  else
    __krrRouteWindowLoadElement(__krrElement(__krrNativeDom("querySelector", "html > frameset")));
  const resourceDispatchState = {};
  const resourcePresence = String(__krrNativeDom("resourcePresence"));
  let [hasImages, hasFrames] = resourcePresence.includes(":")
    ? resourcePresence.split(":").map((value) => value === "1")
    : [document.querySelectorAll("img").length > 0, document.querySelectorAll("iframe").length > 0];
  for (let pass = 0; pass < 8; pass += 1) {
    const framesDispatched = hasFrames
      ? await __krrDispatchPendingLocalFrames(document, resourceDispatchState)
      : false;
    const imagesDispatched = hasImages
      ? await __krrDispatchPendingImages(document, resourceDispatchState)
      : false;
    if (!framesDispatched && !imagesDispatched) break;
    const updatedPresence = String(__krrNativeDom("resourcePresence"));
    [hasImages, hasFrames] = updatedPresence.includes(":")
      ? updatedPresence.split(":").map((value) => value === "1")
      : [
          document.querySelectorAll("img").length > 0,
          document.querySelectorAll("iframe").length > 0,
        ];
    await __krrLifecycleCheckpoint();
  }
  __krrDocumentReadyState = "complete";
  __krrDispatchDocumentReadyStateChange();
  __krrDispatchElementReadyStateChange();
  window.dispatchEvent(new Event("load"));
};
