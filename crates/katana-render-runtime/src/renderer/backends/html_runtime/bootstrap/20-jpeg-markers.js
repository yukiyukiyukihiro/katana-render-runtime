const __krrJpegStartOfFrame = (marker) =>
  (marker >= 192 && marker <= 195) ||
  (marker >= 197 && marker <= 199) ||
  (marker >= 201 && marker <= 203) ||
  (marker >= 205 && marker <= 207);
const __krrReadJpegMarker = (bytes, offset) => {
  if (bytes[offset] !== 255) return null;
  let markerOffset = offset;
  while (bytes[markerOffset] === 255) markerOffset += 1;
  if (markerOffset >= bytes.length || bytes[markerOffset] === 0) return null;
  return { marker: bytes[markerOffset], offset: markerOffset + 1 };
};
const __krrReadJpegSegment = (bytes, offset) => {
  if (offset + 2 > bytes.length) return null;
  const length = (bytes[offset] << 8) | bytes[offset + 1];
  if (length < 2 || offset + length > bytes.length) return null;
  return { start: offset + 2, end: offset + length };
};
const __krrReadJpegQuantizationTables = (bytes, segment, tables) => {
  let offset = segment.start;
  while (offset < segment.end) {
    const descriptor = bytes[offset];
    const precision = descriptor >> 4;
    const tableId = descriptor & 15;
    const length = precision === 0 ? 65 : precision === 1 ? 129 : 0;
    if (tableId > 3 || length === 0 || offset + length > segment.end) return false;
    tables.add(tableId);
    offset += length;
  }
  return offset === segment.end;
};
const __krrReadJpegHuffmanTable = (bytes, offset, end) => {
  if (offset + 17 > end) return null;
  const descriptor = bytes[offset];
  const tableClass = descriptor >> 4;
  const tableId = descriptor & 15;
  if (tableClass > 1 || tableId > 3) return null;
  let values = 0;
  let code = 0;
  const table = Array.from({ length: 17 }, () => new Map());
  for (let length = 1; length <= 16; length += 1) {
    const count = bytes[offset + length];
    values += count;
    code <<= 1;
    if (code + count > 1 << length) return null;
    for (let index = 0; index < count; index += 1)
      table[length].set(code++, bytes[offset + 17 + values - count + index]);
  }
  const nextOffset = offset + 17 + values;
  if (nextOffset > end) return null;
  return { key: `${tableClass}:${tableId}`, table, nextOffset };
};
const __krrReadJpegHuffmanTables = (bytes, segment, tables) => {
  let offset = segment.start;
  while (offset < segment.end) {
    const result = __krrReadJpegHuffmanTable(bytes, offset, segment.end);
    if (result === null) return false;
    tables.set(result.key, result.table);
    offset = result.nextOffset;
  }
  return offset === segment.end;
};
const __krrReadJpegFrame = (bytes, marker, segment) => {
  const length = segment.end - segment.start;
  if (length < 6) return null;
  const height = (bytes[segment.start + 1] << 8) | bytes[segment.start + 2];
  const width = (bytes[segment.start + 3] << 8) | bytes[segment.start + 4];
  const componentCount = bytes[segment.start + 5];
  if (height === 0 || width === 0 || componentCount === 0 || length !== 6 + componentCount * 3)
    return null;
  const componentsById = new Map();
  const components = [];
  for (let offset = segment.start + 6; offset < segment.end; offset += 3) {
    const id = bytes[offset];
    const sampling = bytes[offset + 1];
    const quantizationTable = bytes[offset + 2];
    const component = { id, horizontal: sampling >> 4, vertical: sampling & 15, quantizationTable };
    if (
      id === 0 ||
      component.horizontal === 0 ||
      component.vertical === 0 ||
      quantizationTable > 3 ||
      componentsById.has(id)
    )
      return null;
    componentsById.set(id, component);
    components.push(component);
  }
  return { marker, width, height, components, componentsById };
};
const __krrReadJpegScanComponents = (bytes, segment, state) => {
  const length = segment.end - segment.start;
  const count = bytes[segment.start];
  if (count === 0 || length !== 4 + count * 2) return null;
  const components = [];
  for (let offset = segment.start + 1; offset < segment.start + 1 + count * 2; offset += 2) {
    const component = state.frame.componentsById.get(bytes[offset]);
    const tables = bytes[offset + 1];
    if (
      component === undefined ||
      !state.quantizationTables.has(component.quantizationTable) ||
      !state.huffmanTables.has(`0:${tables >> 4}`) ||
      !state.huffmanTables.has(`1:${tables & 15}`)
    )
      return null;
    components.push({ ...component, tables });
  }
  return components;
};
