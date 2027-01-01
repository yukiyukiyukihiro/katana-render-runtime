import { isDeepStrictEqual } from "node:util";
import { physicalFileIdentity } from "./raster-comparison-binding";
import {
  newFilePath,
  rasterSessionOptions,
  readOfficialRasterSessionSeedOptions,
  writeAndVerifyRasterConfig,
} from "./raster-production-session-candidate-config";
import { sessionAbsolute } from "./raster-production-session-config";
import type { OfficialRasterSessionSeedInput } from "./raster-production-session-official-seed-input";
import { RasterProductionSession } from "./raster-production-session-raster-production-session-static-pinned";
export function writeInitialOfficialRasterSessionConfig(input: OfficialRasterSessionSeedInput) {
  const seedOptionsPath = sessionAbsolute(input.seedOptionsPath),
    seedOptions = readOfficialRasterSessionSeedOptions(seedOptionsPath),
    endpoints = seedOptions.endpoints,
    reservedEndpointName = "official-session-seed-options";
  if (endpoints.some((row) => row.name === reservedEndpointName)) {
    throw new Error("Raster seed endpoint name is reserved");
  }
  const seedOptionsEndpoint = {
      name: reservedEndpointName,
      kind: "config" as const,
      version: "katana-mermaid-raster-session-seed-v1",
      path: seedOptionsPath,
    },
    configPath = newFilePath(input.configPath),
    options = rasterSessionOptions(
      input,
      {
        observerPython: seedOptions.observerPython,
        endpoints: [...endpoints, seedOptionsEndpoint],
      },
      "official",
    ),
    pinnedInputs = [
      [seedOptionsPath, seedOptions.seedOptionsIdentity] as const,
      ...[options.observerPython, ...endpoints.map((row) => row.path)].map(
        (filePath) => [filePath, physicalFileIdentity(filePath)] as const,
      ),
    ];
  new RasterProductionSession(options);
  const result = writeAndVerifyRasterConfig(configPath, options),
    readback = RasterProductionSession.fromPinnedConfig(result.path, result.sha256);
  if (!isDeepStrictEqual(readback.options, options)) {
    throw new Error("Seeded official raster config differs after strict readback");
  }
  for (const [filePath, identity] of pinnedInputs) {
    if (!isDeepStrictEqual(identity, physicalFileIdentity(filePath))) {
      throw new Error(`Raster seed endpoint changed while writing config: ${filePath}`);
    }
  }
  return result;
}
