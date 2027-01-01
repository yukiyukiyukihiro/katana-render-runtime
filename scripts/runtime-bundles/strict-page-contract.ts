import { z } from "zod";
import { sharedSvgCaptureRoute } from "./runtime-unused-origin";

export const strictCaptureSources = [
  "scripts/mermaid/raster-capture-observation-snapshot.ts",
  "scripts/mermaid/raster-capture-observation-assign-strict-svg.ts",
] as const;
export const strictCaptureSource = strictCaptureSources[0];
export const strictImageSource = "scripts/mermaid/strict-svg-external-images.ts";
export const officialStrictConsumerRoute = [
  {
    sourcePath: "scripts/mermaid/official-renderer-render-vendor-original-svg.ts",
    sourceSha256: "dea0daba919360424ba2fb4e5fd7381d10d8f3c11335f3e2fab038fa60a5d112",
  },
  {
    sourcePath: "scripts/mermaid/rasterize-svg-dir.ts",
    sourceSha256: "78b99742590e057fb5aa66cbf40c1ed8d59492971671b7a4f4f4e59f3f658f02",
  },
  {
    sourcePath: "scripts/mermaid/raster-capture-observation-assign-strict-svg.ts",
    sourceSha256: "582f85a816d6fa7a41336d53d15b527e6e214c5124e11b691ca084cd43abb0ab",
  },
  {
    sourcePath: "scripts/mermaid/raster-capture-observation-snapshot.ts",
    sourceSha256: "7f1e10bde13b1279444b80509608bfc96d1c4fa09cdfb87653663ad879948d06",
  },
  {
    sourcePath: strictImageSource,
    sourceSha256: "fce80ffe2c30649308fcabe1f47ac65250bfb03085506e7d3bc9f58fcefe9515",
  },
  ...sharedSvgCaptureRoute.filter(
    ({ sourcePath }) =>
      ![
        "scripts/mermaid/raster-capture-observation-snapshot.ts",
        "scripts/mermaid/rasterize-svg-dir.ts",
      ].includes(sourcePath),
  ),
  {
    sourcePath: "scripts/mermaid/official-renderer-mermaid.ts",
    sourceSha256: "82dc73050eac4696ce989cb9f566daefa536797f527a1d531818437883fda7cb",
  },
  {
    sourcePath: "scripts/mermaid/official-renderer-asset-inputs.ts",
    sourceSha256: "ec55f7a3de65b06a8c1bbd3e4ec80b2e97c7ae39f7d41db2bfbdca9c961ef90d",
  },
  {
    sourcePath: "scripts/mermaid/diagram-update.ts",
    sourceSha256: "1bdbe5e73f85d5492baccaacb2effc2df71414592821816ab38a4a34ab21f6d2",
  },
] as const;

const strictSourceBindingSchema = z
  .object({
    sourcePath: z.string(),
    sourceSha256: z.string().regex(/^[a-f0-9]{64}$/u),
  })
  .strict();
const strictRangeSchema = z
  .object({ start: z.number().int().nonnegative(), end: z.number().int().positive() })
  .strict();
export const officialStrictProgramSchema = strictSourceBindingSchema
  .extend({
    method: z.literal("renderVendorOriginalSvg").optional(),
    role: z.literal("callback"),
    mode: z.literal("strictVendorOriginal"),
    start: z.number().int().nonnegative(),
    end: z.number().int().positive(),
    removals: z.array(strictRangeSchema),
    data: z.string().nullable(),
    runtimeAstSha256: z.string().regex(/^[a-f0-9]{64}$/u),
    callAstSha256: z.string().regex(/^[a-f0-9]{64}$/u),
    consumerRoute: z
      .array(strictSourceBindingSchema)
      .refine(
        (route) =>
          route.map((binding) => binding.sourcePath).join("/") ===
          officialStrictConsumerRoute.map((binding) => binding.sourcePath).join("/"),
        "unknown official strict consumer route",
      ),
  })
  .strict()
  .refine((program) => program.start < program.end, "unknown official strict callback span")
  .refine(
    (program) =>
      officialStrictConsumerRoute.some((binding) => binding.sourcePath === program.sourcePath) &&
      program.consumerRoute.some(
        (binding) =>
          binding.sourcePath === program.sourcePath &&
          binding.sourceSha256 === program.sourceSha256,
      ),
    "unknown official strict program source pin",
  );

// 全sourceの再構成ではなく、既存の正規caller/branchを有限のAST registryで照合する。
export const officialStrictCallerMethods = {
  "scripts/mermaid/official-renderer-mermaid.ts": {
    start: "669c04ac0ad5836ce654e62c9400ae9865ed0b0aa651581d25837d1c20e63612",
    stop: "98031f1b5e3c0fc3fbb6d8be7934f49f7f365cbf2a27eb4ef3c6cdd29f875c6f",
    render: "89c85b56880ccf1b276578db760b9835a8fe125a5d8d07780f0c75802a7d77ce",
    renderPage: "b96b9d6b0af0aaddda93bc32ea14b01c74fa79b66095bf88d642812b32da5d66",
  },
  "scripts/mermaid/rasterize-svg-dir.ts": {
    run: "b2a0f03dd35026512b55b55b3a46c5d97f6f204b272a0a97132a2f243090a8de",
    start: "8fe99caaea6e26702abee8794c73d4c8f508a2b1ca9daafb821d8ec3ad218f71",
    stop: "55b81608646816ac9bb690a3b9877feb3c15623e5a2ecdcbedf21cd446c1c102",
    rasterizeAll: "93c8221486b24d814843bd0dac629bd19086f897c939c0d7995634ac9c93ec1f",
  },
} as const;
export const officialStrictHelperFunctions = {
  prepareStrictSvgCapture: "653ba9e1a673dd741c035cfa3205da9b38120638f09dc21ba602ba5c2468b718",
  assignStrictSvg: "65d171841d33751fad405b751dc7e2591ed833a5dd9a76efd9d11f06333237a6",
  observeCaptureSnapshot: "bda9006f824aca086c5d461c3cc42bf9b6af4fe95e59c250c5e1949173f0fe8b",
  waitForStrictSvgExternalImages:
    "6ba0cc16e1533d6120ce1c975a2da3c992946febbf196a6cff909d3a5d60027a",
} as const;
