import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { z } from "zod";
export const root = fs.realpathSync(path.resolve(import.meta.dir, "../.."));
export const directory = fs.mkdtempSync(path.join(os.tmpdir(), "mathjax-evidence-contract-"));
export const objectSchema = z.record(z.string(), z.unknown());
export const objectsSchema = z.array(objectSchema);
export function currentReceipt() {
  const pointer = objectSchema.parse(
    JSON.parse(
      fs.readFileSync(path.join(root, "tmp/quality/mathjax-audit-evidence/current.json"), "utf8"),
    ),
  );
  const receiptPath = z.string().parse(pointer.path);
  return objectSchema.parse(JSON.parse(fs.readFileSync(receiptPath, "utf8")));
}
export function changePin(value: Record<string, unknown>, field: string, index = 0) {
  const records = objectsSchema.parse(value[field]);
  const pin = records[index];
  if (!pin) throw new Error("missing actual evidence pin");
  pin.sha256 = "0".repeat(64);
  value[field] = records;
}
