const __krrSvgLatin1Text = (bytes) => {
  const chunkSize = 8192;
  const chunks = [];
  for (let offset = 0; offset < bytes.length; offset += chunkSize)
    chunks.push(String.fromCharCode(...bytes.slice(offset, offset + chunkSize)));
  return chunks.join("");
};
const __krrSkipXmlWhitespace = (text, offset) => {
  while (offset < text.length && /[\t\n\r ]/.test(text[offset])) offset += 1;
  return offset;
};
const __krrXmlTerminatorEnd = (text, offset, terminator) => {
  const end = text.indexOf(terminator, offset);
  return end < 0 ? -1 : end + terminator.length;
};
const __krrSvgDoctypeEnd = (text, start) => {
  const matched = /^<!DOCTYPE[\t\n\r ]+(?:"[^"]*"|'[^']*'|\[[\s\S]*?\]|[^>])*>/i.exec(
    text.slice(start),
  );
  return matched === null ? -1 : start + matched[0].length;
};
const __krrSvgPreambleItem = (text, offset, sawDoctype) => {
  if (text.startsWith("<!--", offset))
    return { end: __krrXmlTerminatorEnd(text, offset, "-->"), doctype: false };
  if (text.startsWith("<?", offset))
    return { end: __krrXmlTerminatorEnd(text, offset, "?>"), doctype: false };
  if (!sawDoctype && text.slice(offset, offset + 9).toUpperCase() === "<!DOCTYPE") {
    if (!/[\t\n\r ]/.test(text[offset + 9])) return { end: -1, doctype: true };
    return { end: __krrSvgDoctypeEnd(text, offset), doctype: true };
  }
  return null;
};
const __krrSvgBytesAreDecodable = (bytes) => {
  const text = __krrSvgLatin1Text(bytes);
  let offset = bytes[0] === 239 && bytes[1] === 187 && bytes[2] === 191 ? 3 : 0;
  offset = __krrSkipXmlWhitespace(text, offset);
  if (text.slice(offset, offset + 5) === "<?xml") {
    if (!/[\t\n\r ]/.test(text[offset + 5])) return false;
    offset = __krrXmlTerminatorEnd(text, offset, "?>");
    if (offset < 0) return false;
    offset = __krrSkipXmlWhitespace(text, offset);
  }
  let sawDoctype = false;
  for (;;) {
    const item = __krrSvgPreambleItem(text, offset, sawDoctype);
    if (item === null) break;
    if (item.end < 0) return false;
    sawDoctype ||= item.doctype;
    offset = __krrSkipXmlWhitespace(text, item.end);
  }
  return /^<svg(?:[\t\n\r />])/.test(text.slice(offset));
};
const __krrImageBytesAreDecodable = (mediaType, bytes) => {
  if (mediaType === "image/gif") return __krrGifBytesAreDecodable(bytes);
  // JPEG は SOI/EOI だけでは破損データを見逃すため、フレームと走査を構造まで検証する。
  if (mediaType === "image/jpeg") return __krrJpegBytesAreDecodable(bytes);
  if (mediaType === "image/svg+xml") return __krrSvgBytesAreDecodable(bytes);
  return false;
};
const __krrPercentEncodedImageBytes = (payload) => {
  const bytes = [];
  for (let offset = 0; offset < payload.length; ) {
    const character = payload[offset];
    if (character === "%") {
      const encoded = payload.slice(offset + 1, offset + 3);
      if (!/^[0-9A-Fa-f]{2}$/.test(encoded)) return null;
      bytes.push(Number.parseInt(encoded, 16));
      offset += 3;
      continue;
    }
    const codePoint = payload.codePointAt(offset);
    if (codePoint === undefined || codePoint > 127) return null;
    bytes.push(codePoint);
    offset += 1;
  }
  return bytes;
};
