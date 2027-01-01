const __krrGifUint16 = (bytes, offset) => bytes[offset] | (bytes[offset + 1] << 8);
const __krrGifColorTableEnd = (bytes, offset, packed) => {
  if ((packed & 0x80) === 0) return offset;
  const end = offset + 3 * (1 << ((packed & 0x07) + 1));
  return end <= bytes.length ? end : null;
};
const __krrGifSkipSubBlocks = (bytes, offset, mustContainData) => {
  let sawData = false;
  while (offset < bytes.length) {
    const length = bytes[offset];
    offset += 1;
    if (length === 0) return !mustContainData || sawData ? offset : null;
    const end = offset + length;
    if (end > bytes.length) return null;
    sawData = true;
    offset = end;
  }
  return null;
};
const __krrGifScreen = (bytes) => {
  const startsWith = (prefix) => prefix.every((value, index) => bytes[index] === value);
  const supportedHeader =
    startsWith([71, 73, 70, 56, 55, 97]) || startsWith([71, 73, 70, 56, 57, 97]);
  if (!supportedHeader || bytes.length < 13) return null;
  const width = __krrGifUint16(bytes, 6);
  const height = __krrGifUint16(bytes, 8);
  if (width === 0 || height === 0) return null;
  const globalColorTable = (bytes[10] & 0x80) !== 0;
  const offset = __krrGifColorTableEnd(bytes, 13, bytes[10]);
  return offset === null ? null : { width, height, globalColorTable, offset };
};
const __krrGifImageEnd = (bytes, offset, screen) => {
  if (bytes.length - offset < 9) return null;
  const left = __krrGifUint16(bytes, offset);
  const top = __krrGifUint16(bytes, offset + 2);
  const width = __krrGifUint16(bytes, offset + 4);
  const height = __krrGifUint16(bytes, offset + 6);
  const packed = bytes[offset + 8];
  const fitsScreen = left + width <= screen.width && top + height <= screen.height;
  if (width === 0 || height === 0 || !fitsScreen || (!screen.globalColorTable && !(packed & 0x80)))
    return null;
  const dataStart = __krrGifColorTableEnd(bytes, offset + 9, packed);
  if (dataStart === null || dataStart >= bytes.length) return null;
  const lzwCodeSize = bytes[dataStart];
  if (lzwCodeSize < 2 || lzwCodeSize > 8) return null;
  return __krrGifSkipSubBlocks(bytes, dataStart + 1, true);
};
const __krrGifNextBlock = (bytes, offset, screen) => {
  const marker = bytes[offset];
  if (marker === 0x3b) return { complete: true, image: false, offset: offset + 1 };
  if (marker === 0x21) {
    if (offset + 1 >= bytes.length) return null;
    const nextOffset = __krrGifSkipSubBlocks(bytes, offset + 2, false);
    return nextOffset === null ? null : { complete: false, image: false, offset: nextOffset };
  }
  if (marker !== 0x2c) return null;
  const nextOffset = __krrGifImageEnd(bytes, offset + 1, screen);
  return nextOffset === null ? null : { complete: false, image: true, offset: nextOffset };
};
// GIF は logical-screen descriptor、色テーブル、画像descriptorとdata sub-blockを検証する。
const __krrGifBytesAreDecodable = (bytes) => {
  const screen = __krrGifScreen(bytes);
  if (screen === null) return false;
  let offset = screen.offset;
  let sawImage = false;
  while (offset < bytes.length) {
    const block = __krrGifNextBlock(bytes, offset, screen);
    if (block === null) return false;
    if (block.complete) return sawImage && block.offset === bytes.length;
    sawImage ||= block.image;
    offset = block.offset;
  }
  return false;
};
