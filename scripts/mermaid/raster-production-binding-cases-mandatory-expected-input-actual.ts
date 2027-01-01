import { expect, test } from "bun:test";
import type { JsonFields, JsonObject } from "./raster-json-input";
import {
  createRasterProductionReceipt,
  parseRasterProductionReceipt,
  type RasterProductionReceipt,
  rasterSha256,
  verifyRasterProductionBinding,
} from "./raster-production-binding";
import { hash, sample } from "./raster-production-binding-fixture-sample";
export function registerMandatoryExpectedInputActual(): void {
  test("mandatory expected-input to actual SVG DOM chain rejects each independent mutation", () => {
    for (const field of [
      "inputSha256",
      "expectedDomSha256",
      "assignedDomSha256",
      "beforeDomSha256",
      "endDomSha256",
    ] as const) {
      const data = sample(),
        changed = { ...structuredClone(data.receipt) };
      const changedRow = changed.rows[0];
      if (changedRow === undefined) throw new Error("Missing test row");
      changedRow.capture.svg[field] = hash("wrong DOM or raw input");
      expect(() => createRasterProductionReceipt(changed)).toThrow();
    }
    const data = sample();
    const firstRow = data.receipt.rows[0];
    if (firstRow === undefined) throw new Error("Missing test row");
    const oldSchema: JsonObject = { ...structuredClone(firstRow.capture) };
    delete oldSchema.svg;
    const changed: JsonFields<RasterProductionReceipt> = { ...structuredClone(data.receipt) };
    changed.rows = [{ ...firstRow, capture: oldSchema }];
    expect(() =>
      verifyRasterProductionBinding(
        Buffer.from(JSON.stringify(changed)),
        { ...data.trusted, receiptSha256: hash(JSON.stringify(changed)) },
        [data.pair],
        data.endpoints,
      ),
    ).toThrow();
  });
  test("preserves exact large device and inode identities through receipt parsing", () => {
    const data = sample();
    const changed = structuredClone(data.receipt);
    const endpoint = changed.endpoints[0];
    if (endpoint === undefined) throw new Error("Missing test endpoint");
    endpoint.before.dev = "9007199254740992";
    endpoint.before.ino = "9007199254740993";
    endpoint.end = { ...endpoint.before };
    const parsed = parseRasterProductionReceipt(createRasterProductionReceipt(changed));
    expect(parsed.endpoints[0]?.before.dev).toBe("9007199254740992");
    expect(parsed.endpoints[0]?.before.ino).toBe("9007199254740993");
  });
  test("rejects adjacent large inode drift instead of rounding it away", () => {
    const data = sample();
    const changed = structuredClone(data.receipt);
    const endpoint = changed.endpoints[0];
    if (endpoint === undefined) throw new Error("Missing test endpoint");
    endpoint.before.dev = "9007199254740992";
    endpoint.before.ino = "9007199254740993";
    endpoint.end = { ...endpoint.before, ino: "9007199254740994" };
    expect(() => createRasterProductionReceipt(changed)).toThrow("Producer/tool endpoint drift");
  });
  test("rejects unsafe numeric and noncanonical identity encodings", () => {
    for (const value of [Number.MAX_SAFE_INTEGER + 1, "01", "1e3", "1.0", "0"]) {
      const data = sample();
      const changed = structuredClone(data.receipt);
      const endpoint = changed.endpoints[0];
      if (endpoint === undefined) throw new Error("Missing test endpoint");
      endpoint.before.ino = value;
      endpoint.end = { ...endpoint.before };
      expect(() => createRasterProductionReceipt(changed)).toThrow();
    }
  });
  test("rejects unsafe observed endpoint identities even when their rounded text matches", () => {
    const data = sample();
    const changed = structuredClone(data.receipt);
    const receiptEndpoint = changed.endpoints[0];
    if (receiptEndpoint === undefined) throw new Error("Missing test endpoint");
    receiptEndpoint.before.dev = "9007199254740992";
    receiptEndpoint.before.ino = "9007199254740993";
    receiptEndpoint.end = { ...receiptEndpoint.before };
    const observed = structuredClone(data.endpoints);
    const observedEndpoint = observed[0];
    if (observedEndpoint === undefined) throw new Error("Missing observed endpoint");
    observedEndpoint.before.dev = 9007199254740992;
    // legacy numeric identityの丸めを再現し、隣接する正確なinodeとの差を拒否する。
    observedEndpoint.before.ino = Number(9007199254740993n);
    observedEndpoint.end = { ...observedEndpoint.before };
    const bytes = createRasterProductionReceipt(changed);
    expect(() =>
      verifyRasterProductionBinding(
        bytes,
        { ...data.trusted, receiptSha256: rasterSha256(bytes) },
        [data.pair],
        observed,
      ),
    ).toThrow("Invalid identity integer");
  });
}
