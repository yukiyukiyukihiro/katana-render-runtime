import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import { z } from "zod";
import { fileSha256 } from "../mermaid/mermaid-pair-manifest";
import { diagnosticArgv, owned, unicode } from "./runtime-mathjax-audit-evidence-inputs";
import { inspectUnusedBiomeReport } from "./runtime-unused-biome";
export const recordSchema = z.strictObject({
  path: z.string(),
  sha256: z.string().regex(/^[a-f0-9]{64}$/),
  size: z.number().int().nonnegative(),
});
const invocationSchema = z.strictObject({
  argv: z.array(z.string()),
  exit: z.number().int(),
  codeSha256: z.string().regex(/^[a-f0-9]{64}$/),
});
export const receiptSchema = z.strictObject({
  schema: z.literal("krr-mathjax-owned-evidence-v1"),
  status: z.literal("completed"),
  root: z.string(),
  directory: z.string(),
  observedAt: z.iso.datetime(),
  argv: z.array(z.string()),
  bunVersion: z.string(),
  environment: z.record(z.string(), z.string()),
  inputsBefore: z.array(recordSchema),
  inputsAfter: z.array(recordSchema),
  artifacts: z.array(recordSchema),
  owned: invocationSchema,
  unicode: invocationSchema,
});
export function readDiagnostic(
  directory: string,
  name: string,
  invocation: z.infer<typeof invocationSchema>,
) {
  const code = fs.readFileSync(path.join(directory, `${name}.js`), "utf8");
  if (fileSha256(path.join(directory, `${name}.js`)) !== invocation.codeSha256)
    throw new Error("MathJax evidence diagnostic input hash drift");
  const diagnostics = inspectUnusedBiomeReport(
    JSON.parse(fs.readFileSync(path.join(directory, `${name}.json`), "utf8")),
    invocation.exit,
  );
  return { code, diagnostics, exit: invocation.exit, codeSha256: invocation.codeSha256 };
}
export function validateDiagnosticConfiguration(
  root: string,
  directory: string,
  receipt: z.infer<typeof receiptSchema>,
) {
  const config = z
    .record(z.string(), z.unknown())
    .parse(JSON.parse(fs.readFileSync(path.join(root, "biome.json"), "utf8")));
  config.files = { includes: ["**/*.js"] };
  if (
    !isDeepStrictEqual(
      JSON.parse(fs.readFileSync(path.join(directory, "biome-context-probe.json"), "utf8")),
      config,
    )
  )
    throw new Error("MathJax evidence diagnostic config drift");
  for (const [name, invocation] of [
    [owned, receipt.owned],
    [unicode, receipt.unicode],
  ] as const) {
    if (!isDeepStrictEqual(invocation.argv, diagnosticArgv(root, directory, name)))
      throw new Error("MathJax evidence diagnostic argv mismatch");
  }
}
export function mathJaxEvidenceSemanticFingerprint(receipt: z.infer<typeof receiptSchema>): string {
  return createHash("sha256")
    .update(
      JSON.stringify({
        inputsAfter: receipt.inputsAfter,
        environment: receipt.environment,
        bunVersion: receipt.bunVersion,
      }),
    )
    .digest("hex");
}
