import fs from "node:fs";
import type { FileRecord } from "./native-build-receipt";
export function identity(pin: FileRecord) {
  const stat = fs.statSync(pin.path, { bigint: true });
  return {
    ...pin,
    device: Number(stat.dev),
    inode: Number(stat.ino),
    mtimeNs: stat.mtimeNs.toString(),
    ctimeNs: stat.ctimeNs.toString(),
  };
}
