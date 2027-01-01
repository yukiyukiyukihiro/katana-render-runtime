function katanaDrawioClassList(node) {
  return {
    add(name) {
      katanaSetDrawioClasses(node, [...katanaDrawioClasses(node), name]);
    },
    remove(name) {
      katanaSetDrawioClasses(
        node,
        katanaDrawioClasses(node).filter((it) => it !== name),
      );
    },
    contains(name) {
      return katanaDrawioClasses(node).includes(name);
    },
  };
}
function katanaDrawioClasses(node) {
  return String(node.className || "")
    .split(/\s+/)
    .filter(Boolean);
}
function katanaSetDrawioClasses(node, values) {
  node.setAttribute("class", Array.from(new Set(values)).join(" "));
}
function katanaDrawioNodeClassName(node) {
  if (katanaIsDrawioSvgForeignObject(node)) {
    return "[object SVGForeignObjectElement]";
  }
  return "[object Element]";
}
function katanaIsDrawioSvgForeignObject(node) {
  return [
    katanaDrawioNodeNamespace(node).includes("svg"),
    katanaDrawioNodeLocalName(node) === "foreignobject",
  ].every(Boolean);
}
function katanaDrawioNodeNamespace(node) {
  return String(node.namespaceURI || "");
}
function katanaDrawioNodeLocalName(node) {
  return String(node.localName || "").toLowerCase();
}
