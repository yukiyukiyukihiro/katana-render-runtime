import fs from "node:fs";
import type { JsonObject } from "./stage-score-suite-fixture-navigation-link-fixtures";
export function withRewrittenReceipt(file: string, receipt: JsonObject, verify: () => void): void {
  const original = fs.readFileSync(file);
  try {
    fs.writeFileSync(file, JSON.stringify(receipt));
    verify();
  } finally {
    fs.writeFileSync(file, original);
  }
}
