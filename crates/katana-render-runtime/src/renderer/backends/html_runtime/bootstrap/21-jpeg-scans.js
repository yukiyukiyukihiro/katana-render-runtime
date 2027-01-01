const __krrFindJpegScanMarker = (bytes, offset) => {
  let scanOffset = offset;
  while (scanOffset < bytes.length) {
    if (bytes[scanOffset] !== 255) {
      scanOffset += 1;
      continue;
    }
    const markerOffset = scanOffset;
    scanOffset += 1;
    while (bytes[scanOffset] === 255) scanOffset += 1;
    if (scanOffset >= bytes.length) return null;
    const marker = bytes[scanOffset];
    scanOffset += 1;
    if (marker === 0 || (marker >= 208 && marker <= 215)) continue;
    return markerOffset;
  }
  return null;
};
const __krrReadJpegRestartInterval = (bytes, segment, state) => {
  if (segment.end - segment.start !== 2) return false;
  state.restartInterval = (bytes[segment.start] << 8) | bytes[segment.start + 1];
  return true;
};
const __krrReadJpegScan = (bytes, segment, state) => {
  const components = __krrReadJpegScanComponents(bytes, segment, state);
  if (components === null) return null;
  state.hasScan = true;
  if (state.frame.marker === 192 && components.length === state.frame.components.length)
    return __krrDecodeBaselineJpegEntropy(
      bytes,
      segment.end,
      state.frame,
      components,
      state.huffmanTables,
      state.restartInterval,
    );
  return __krrFindJpegScanMarker(bytes, segment.end);
};
const __krrJpegMarkerHasNoSegment = (marker) => marker === 1 || (marker >= 208 && marker <= 215);
const __krrAdvanceJpegSegment = (bytes, marker, offset, state) => {
  const segment = __krrReadJpegSegment(bytes, offset);
  if (segment === null) return null;
  if (marker === 219)
    return __krrReadJpegQuantizationTables(bytes, segment, state.quantizationTables)
      ? segment.end
      : null;
  if (marker === 196)
    return __krrReadJpegHuffmanTables(bytes, segment, state.huffmanTables) ? segment.end : null;
  if (marker === 221)
    return __krrReadJpegRestartInterval(bytes, segment, state) ? segment.end : null;
  if (__krrJpegStartOfFrame(marker)) {
    state.frame = __krrReadJpegFrame(bytes, marker, segment);
    state.hasFrame = state.frame !== null;
    return state.hasFrame ? segment.end : null;
  }
  return marker === 218 && state.hasFrame ? __krrReadJpegScan(bytes, segment, state) : segment.end;
};
const __krrAdvanceJpeg = (bytes, marker, offset, state) => {
  if (marker === 217)
    return state.hasFrame && state.hasScan && offset === bytes.length ? true : null;
  if (__krrJpegMarkerHasNoSegment(marker)) return offset;
  return __krrAdvanceJpegSegment(bytes, marker, offset, state);
};
const __krrJpegBytesAreDecodable = (bytes) => {
  if (bytes.length < 4 || bytes[0] !== 255 || bytes[1] !== 216) return false;
  const state = {
    hasFrame: false,
    hasScan: false,
    quantizationTables: new Set(),
    huffmanTables: new Map(),
    frame: null,
    restartInterval: 0,
  };
  for (let offset = 2; offset < bytes.length; ) {
    const marker = __krrReadJpegMarker(bytes, offset);
    if (marker === null) return false;
    const nextOffset = __krrAdvanceJpeg(bytes, marker.marker, marker.offset, state);
    if (nextOffset === true) return true;
    if (nextOffset === null) return false;
    offset = nextOffset;
  }
  return false;
};
