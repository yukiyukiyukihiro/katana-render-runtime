import fs from "node:fs";
import {
  absolute,
  type DirectoryStamp,
  digest,
  keys,
  object,
  text,
} from "./raster-comparison-binding-role-config-input";
import type { JsonInput } from "./raster-json-input";
import {
  type RasterFileIdentity,
  rasterSha256,
  sameRasterFileIdentity,
} from "./raster-production-binding";
export function pinnedBuilderInput(
  file: string,
  expected: string | undefined,
  pins: Map<string, RasterFileIdentity>,
) {
  const canonical = absolute(file),
    value = readPhysicalFile(canonical);
  if (expected !== undefined && value.identity.sha256 !== digest(expected))
    throw new Error(`Raster builder input SHA differs: ${file}`);
  const previous = pins.get(canonical);
  if (previous !== undefined && !sameRasterFileIdentity(previous, value.identity))
    throw new Error(`Raster builder input changed: ${file}`);
  pins.set(canonical, value.identity);
  return value;
}
export function proofBuilderInput(value: JsonInput, pins: Map<string, RasterFileIdentity>) {
  const pin = object(value, "raster process input pin");
  keys(pin, ["path", "sha256", "size"]);
  const read = pinnedBuilderInput(absolute(pin.path), digest(pin.sha256), pins);
  if (read.bytes.length !== pin.size) throw new Error("Raster process input size differs");
  return read;
}
export function builderNanoseconds(value: JsonInput) {
  const decimal = text(value);
  if (!/^(0|[1-9]\d{0,19})$/.test(decimal)) throw new Error("Invalid raster owner timestamp");
  return BigInt(decimal);
}
export function readPhysicalFile(filePath: string): {
  identity: RasterFileIdentity;
  bytes: Buffer;
} {
  absolute(filePath);
  const before = fs.lstatSync(filePath, { bigint: true }),
    canonical = fs.realpathSync(filePath);
  if (!before.isFile() || before.isSymbolicLink())
    throw new Error(`Raster input must be a regular file: ${filePath}`);
  const fd = fs.openSync(filePath, fs.constants.O_RDONLY | (fs.constants.O_NOFOLLOW ?? 0));
  try {
    const opened = fs.fstatSync(fd, { bigint: true });
    const sameStamp = (stamp: fs.BigIntStats) =>
      stamp.isFile() &&
      stamp.dev === before.dev &&
      stamp.ino === before.ino &&
      stamp.mode === before.mode &&
      stamp.size === before.size &&
      stamp.mtimeNs === before.mtimeNs &&
      stamp.ctimeNs === before.ctimeNs;
    if (!sameStamp(opened))
      throw new Error(`Raster comparison input changed while opening: ${filePath}`);
    const bytes = fs.readFileSync(fd),
      after = fs.lstatSync(filePath, { bigint: true });
    let fdAfter: fs.BigIntStats | null = null;
    let canonicalAfter: string | null = null;
    const fdChanged = () => {
      fdAfter = fs.fstatSync(fd, { bigint: true });
      return !sameStamp(fdAfter);
    };
    const canonicalChanged = () => {
      canonicalAfter = fs.realpathSync(filePath);
      return canonicalAfter !== canonical;
    };
    if (
      after.isSymbolicLink() ||
      !sameStamp(after) ||
      fdChanged() ||
      canonicalChanged() ||
      BigInt(bytes.length) !== before.size
    ) {
      const diagnostic = {
        before: directoryStamp(before),
        after: directoryStamp(after),
        fdAfter: fdAfter === null ? null : directoryStamp(fdAfter),
        canonicalBefore: canonical,
        canonicalAfter,
        bytesLength: bytes.length,
        expectedSize: before.size.toString(),
      };
      throw new Error(
        `Raster comparison input changed while reading: ${filePath} ${JSON.stringify(diagnostic)}`,
      );
    }
    return {
      bytes,
      identity: {
        path: filePath,
        canonical,
        sha256: rasterSha256(bytes),
        size: boundedStatNumber(before.size, "size"),
        dev: before.dev.toString(),
        ino: before.ino.toString(),
        mode: boundedStatNumber(before.mode, "mode"),
      },
    };
  } finally {
    fs.closeSync(fd);
  }
}
function boundedStatNumber(value: bigint, label: string): number {
  const result = Number(value);
  if (!Number.isSafeInteger(result) || result < 0) {
    throw new Error(`Raster ${label} exceeds safe integer`);
  }
  return result;
}
export function directoryStamp(stamp: fs.BigIntStats): Omit<DirectoryStamp, "path"> {
  return {
    dev: stamp.dev.toString(),
    ino: stamp.ino.toString(),
    mode: boundedStatNumber(stamp.mode, "mode"),
    size: boundedStatNumber(stamp.size, "size"),
    mtimeNs: stamp.mtimeNs.toString(),
    ctimeNs: stamp.ctimeNs.toString(),
  };
}
