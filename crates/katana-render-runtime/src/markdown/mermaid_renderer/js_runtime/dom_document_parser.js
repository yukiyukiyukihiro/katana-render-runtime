function katanaParseHtmlDocument(source) {
  const detached = createDetachedDocument();
  const parsed = parseInnerHtml(String(source), false);
  const html = parsed.find((node) => node.localName === "html");
  if (html) {
    attachOwnerDocument(html, detached);
    detached.documentElement = html;
    detached.head = html.querySelector("head") ?? detached.createElement("head");
    detached.body = html.querySelector("body") ?? detached.createElement("body");
    return detached;
  }
  for (const child of parsed) {
    detached.body.appendChild(child);
  }
  return detached;
}
function createDetachedDocument() {
  const detached = Object.create(document);
  detached.documentElement = document.createElement("html");
  detached.head = document.createElement("head");
  detached.body = document.createElement("body");
  detached.documentElement.ownerDocument = detached;
  detached.head.ownerDocument = detached;
  detached.body.ownerDocument = detached;
  detached.documentElement.appendChild(detached.head);
  detached.documentElement.appendChild(detached.body);
  detached.defaultView = globalThis;
  detached.nodeType = 9;
  return detached;
}
function attachOwnerDocument(node, ownerDocument) {
  node.ownerDocument = ownerDocument;
  for (const child of node.children) {
    attachOwnerDocument(child, ownerDocument);
  }
}
