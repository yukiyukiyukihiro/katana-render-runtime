import { isDeepStrictEqual } from "node:util";
import {
  requireBrowserProcess,
  sameEndpointList,
} from "./raster-comparison-binding-browser-process";
import { physicalFileIdentity } from "./raster-comparison-binding-physical-file-identity";
import {
  absolute,
  digest,
  keys,
  object,
  type RoleBinding,
  text,
} from "./raster-comparison-binding-role-config-input";
import type { JsonInput } from "./raster-json-input";
import {
  parseRasterProductionReceipt,
  type RasterRole,
  rasterSha256,
  sameRasterFileIdentity,
  type TrustedRasterInput,
} from "./raster-production-binding";
export function readRole(
  ctxReadObservedFile: (filePath: string) => Buffer,
  role: RasterRole,
  value: JsonInput,
  inventory: string[],
): RoleBinding {
  const input = object(value, `${role} raster binding`);
  keys(input, [
    "receiptPath",
    "receiptSha256",
    "attempt",
    "nonce",
    "inventory",
    "observedEndpoints",
    "observedCaptures",
    "observedPairManifests",
    "browserProcess",
  ]);
  const receiptBytes = ctxReadObservedFile(absolute(input.receiptPath));
  const receiptSha256 = digest(input.receiptSha256);
  if (rasterSha256(receiptBytes) !== receiptSha256)
    throw new Error("Externally pinned raster receipt SHA mismatch");
  const receipt = parseRasterProductionReceipt(receiptBytes);
  const trusted: TrustedRasterInput = {
    receiptSha256,
    role,
    attempt: absolute(input.attempt),
    nonce: text(input.nonce),
    inventory,
  };
  if (
    !isDeepStrictEqual(input.inventory, inventory) ||
    receipt.role !== role ||
    receipt.attempt !== trusted.attempt ||
    receipt.nonce !== trusted.nonce ||
    !isDeepStrictEqual(receipt.inventory, inventory)
  ) {
    throw new Error("Trusted raster role/attempt/nonce/inventory differs");
  }
  // 期待観測は外部固定configからのみ受け取り、receiptの自己申告をそのまま信頼しない。
  if (!sameEndpointList(input.observedEndpoints, receipt.endpoints)) {
    throw new Error("Externally pinned raster endpoint observations differ");
  }
  const observations = receipt.rows.map(({ slug, loadedSvgSha256, capture }) => ({
    slug,
    loadedSvgSha256,
    capture,
  }));
  if (!isDeepStrictEqual(input.observedCaptures, observations)) {
    throw new Error("Externally pinned raster capture observations differ");
  }
  if (!Array.isArray(input.observedPairManifests))
    throw new Error("Missing externally pinned pair manifests");
  const manifests = input.observedPairManifests.map((value: JsonInput) => {
    const row = object(value, "trusted pair manifest");
    keys(row, ["slug", "sha256"]);
    return { slug: text(row.slug), sha256: digest(row.sha256) };
  });
  if (
    !isDeepStrictEqual(
      manifests.map((row) => row.slug),
      inventory,
    )
  ) {
    throw new Error("Externally pinned pair manifest inventory differs");
  }
  requireBrowserProcess(input.browserProcess, receipt.endpoints);
  for (const endpoint of receipt.endpoints) {
    if (
      !sameRasterFileIdentity(endpoint.before, endpoint.end) ||
      !sameRasterFileIdentity(physicalFileIdentity(endpoint.end.path), endpoint.end)
    ) {
      throw new Error(`Raster physical endpoint differs: ${endpoint.name}`);
    }
    ctxReadObservedFile(endpoint.end.path);
  }
  return { receiptBytes, trusted, endpoints: receipt.endpoints, observations, manifests };
}
