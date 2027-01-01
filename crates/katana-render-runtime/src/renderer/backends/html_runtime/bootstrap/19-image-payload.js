const __krrBase64Alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
const __krrBase64Index = (value) => __krrBase64Alphabet.indexOf(String.fromCharCode(value));
const __krrBase64PayloadIsValid = (encoded, padding) => {
  for (let index = 0; index < encoded.length - padding; index += 1)
    if (__krrBase64Index(encoded[index]) < 0) return false;
  return true;
};
const __krrBase64QuartetBytes = (encoded, offset) => {
  const first = __krrBase64Index(encoded[offset]);
  const second = __krrBase64Index(encoded[offset + 1]);
  const third = encoded[offset + 2] === 61 ? 0 : __krrBase64Index(encoded[offset + 2]);
  const fourth = encoded[offset + 3] === 61 ? 0 : __krrBase64Index(encoded[offset + 3]);
  if (first < 0 || second < 0 || third < 0 || fourth < 0) return null;
  const bytes = [(first << 2) | (second >> 4)];
  if (encoded[offset + 2] !== 61) bytes.push(((second & 15) << 4) | (third >> 2));
  if (encoded[offset + 3] !== 61) bytes.push(((third & 3) << 6) | fourth);
  return bytes;
};
const __krrBase64ImageBytes = (payload) => {
  const encoded = __krrPercentEncodedImageBytes(payload);
  if (encoded === null || encoded.length % 4 !== 0) return null;
  const padding = encoded.at(-1) === 61 ? (encoded.at(-2) === 61 ? 2 : 1) : 0;
  if (!__krrBase64PayloadIsValid(encoded, padding)) return null;
  const bytes = [];
  for (let offset = 0; offset < encoded.length; offset += 4) {
    const quartet = __krrBase64QuartetBytes(encoded, offset);
    if (quartet === null) return null;
    bytes.push(...quartet);
  }
  return bytes;
};

const __krrDecodeJpegDcCoefficient = (reader, tables, huffmanTables) => {
  const length = reader.decodeSymbol(huffmanTables.get(`0:${tables >> 4}`));
  return length !== null && length <= 11 && reader.readBits(length) !== null;
};
const __krrDecodeJpegAcCoefficients = (reader, tables, huffmanTables) => {
  for (let coefficient = 1; coefficient < 64; ) {
    const symbol = reader.decodeSymbol(huffmanTables.get(`1:${tables & 15}`));
    if (symbol === null) return false;
    const run = symbol >> 4;
    const size = symbol & 15;
    if (size === 0) {
      if (run === 0) return true;
      if (run !== 15 || coefficient + 16 > 64) return false;
      coefficient += 16;
      continue;
    }
    if (size > 10 || coefficient + run >= 64 || reader.readBits(size) === null) return false;
    coefficient += run + 1;
  }
  return true;
};
const __krrDecodeBaselineJpegBlock = (reader, tables, huffmanTables) =>
  __krrDecodeJpegDcCoefficient(reader, tables, huffmanTables) &&
  __krrDecodeJpegAcCoefficients(reader, tables, huffmanTables);
const __krrJpegEntropyReader = (bytes, offset) => {
  let byteOffset = offset;
  let currentByte = 0;
  let remainingBits = 0;
  const readByte = () => {
    if (byteOffset >= bytes.length) return null;
    const value = bytes[byteOffset];
    byteOffset += 1;
    if (value !== 255) return value;
    if (byteOffset >= bytes.length || bytes[byteOffset] !== 0) {
      byteOffset -= 1;
      return null;
    }
    byteOffset += 1;
    return 255;
  };
  const readBits = (count) => {
    let value = 0;
    for (let index = 0; index < count; index += 1) {
      if (remainingBits === 0) {
        const next = readByte();
        if (next === null) return null;
        currentByte = next;
        remainingBits = 8;
      }
      value = (value << 1) | ((currentByte >> (remainingBits - 1)) & 1);
      remainingBits -= 1;
    }
    return value;
  };
  const decodeSymbol = (table) => {
    let code = 0;
    for (let length = 1; length <= 16; length += 1) {
      const bit = readBits(1);
      if (bit === null) return null;
      code = (code << 1) | bit;
      const symbol = table[length].get(code);
      if (symbol !== undefined) return symbol;
    }
    return null;
  };
  const consumeRestartMarker = (expected) => {
    if (
      remainingBits > 0 &&
      (currentByte & ((1 << remainingBits) - 1)) !== (1 << remainingBits) - 1
    )
      return false;
    remainingBits = 0;
    if (bytes[byteOffset] !== 255) return false;
    while (bytes[byteOffset] === 255) byteOffset += 1;
    if (byteOffset >= bytes.length || bytes[byteOffset] !== 208 + expected) return false;
    byteOffset += 1;
    return true;
  };
  return { readBits, decodeSymbol, consumeRestartMarker, offset: () => byteOffset };
};
const __krrBaselineJpegMcuCount = (frame) => {
  const horizontal = Math.max(...frame.components.map((component) => component.horizontal));
  const vertical = Math.max(...frame.components.map((component) => component.vertical));
  return Math.ceil(frame.width / (8 * horizontal)) * Math.ceil(frame.height / (8 * vertical));
};
const __krrDecodeBaselineJpegEntropy = (
  bytes,
  offset,
  frame,
  scanComponents,
  huffmanTables,
  restartInterval,
) => {
  const reader = __krrJpegEntropyReader(bytes, offset);
  const mcuCount = __krrBaselineJpegMcuCount(frame);
  for (let mcu = 0; mcu < mcuCount; mcu += 1) {
    for (const component of scanComponents) {
      for (let block = 0; block < component.horizontal * component.vertical; block += 1) {
        if (!__krrDecodeBaselineJpegBlock(reader, component.tables, huffmanTables)) return null;
      }
    }
    if (
      restartInterval > 0 &&
      mcu + 1 < mcuCount &&
      (mcu + 1) % restartInterval === 0 &&
      !reader.consumeRestartMarker((Math.floor((mcu + 1) / restartInterval) - 1) % 8)
    )
      return null;
  }
  return reader.offset();
};
