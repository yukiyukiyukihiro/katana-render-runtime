function katanaReplaceStyleCssText(style, value, reflectOwner) {
  const previousSuppression = style.suppressOwnerSync === true;
  style.suppressOwnerSync = true;
  try {
    for (const key of Object.keys(style.values)) style.removeProperty(key);
    style.values = {};
    style.priorities = {};
    katanaApplyCssText(style, value);
  } finally {
    style.suppressOwnerSync = previousSuppression;
  }
  if (reflectOwner) katanaSyncOwnerStyleAttribute(style, true);
}
KatanaNode.prototype.setAttribute = function setAttribute(name, value) {
  katanaSetAttributeBase.call(this, name, value);
  if (String(name).toLowerCase() === "style") {
    katanaReplaceStyleCssText(this.style, value, false);
  }
};
function katanaStyleHasProperty(style, name) {
  const key = String(name);
  const camel = katanaStyleCamelName(key);
  return (
    [key, katanaStyleKebabName(key), camel].some((candidate) =>
      Object.hasOwn(style.values, candidate),
    ) || Object.hasOwn(style, camel)
  );
}
