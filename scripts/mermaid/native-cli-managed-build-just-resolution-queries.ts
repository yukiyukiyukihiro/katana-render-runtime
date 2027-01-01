import fs from "node:fs";
import path from "node:path";
import type { ManagedReceipt, ManagedRequest } from "./native-cli-managed-build-schema";
import { owned, requireBound, same } from "./native-cli-managed-process";
export function verifyJustResolutionQueries(
  receipt: ManagedReceipt,
  request: ManagedRequest,
): void {
  const launcher = receipt.snapshotAfter.toolLaunchers.just;
  const queries = receipt.justResolutionQueries;
  if (launcher === undefined) {
    requireBound(queries === undefined, "legacy receipt has new Just resolution evidence");
    return;
  }
  if (queries === undefined || queries.length < 2)
    throw new Error("Just resolution query pair is absent");
  const attempt = path.dirname(receipt.request.path);
  const tools = receipt.snapshotAfter.tools;
  for (const query of queries) {
    const proof = query.observation;
    owned(proof, query.lifecycle, "tool-query");
    same(
      proof.argv,
      [tools.rtk.path, "proxy", ...launcher.resolutionArgv],
      "Just resolution query argv",
    );
    same(proof.environment, request.environment, "Just resolution query environment");
    requireBound(
      proof.cwd === receipt.cwd &&
        proof.attemptToken === receipt.attemptToken &&
        proof.label === "probe-just-resolution" &&
        query.lifecycle.path.startsWith(path.join(attempt, "lifecycle")),
      "Just resolution query attempt binding differs",
    );
    const output = fs.readFileSync(proof.stdout.path, "utf8");
    const outputLines = output.split(/\r?\n/);
    if (outputLines.at(-1) === "") outputLines.pop();
    if (outputLines.length !== 1 || outputLines[0] === undefined || outputLines[0] === "")
      throw new Error("Just resolution output is not one path");
    const resolved = outputLines[0];
    requireBound(
      path.isAbsolute(resolved) &&
        path.normalize(resolved) === resolved &&
        !resolved.split(path.sep).includes("..") &&
        fs.realpathSync(resolved) === tools.just.path &&
        fs.statSync(proof.stderr.path).size === 0,
      "Just resolution target differs",
    );
  }
  requireBound(
    queries.some(
      (query) =>
        BigInt(query.observation.endedNs) <= BigInt(receipt.hostPrebuild.observation.startedNs),
    ) &&
      queries.some(
        (query) => BigInt(query.observation.startedNs) >= BigInt(receipt.buildObservation.endedNs),
      ),
    "Just resolution query endpoints are incomplete",
  );
}
export function verifyManagedReceiptContext(
  receipt: ManagedReceipt,
  receiptPath: string,
  expectedRoot: string,
): string {
  requireBound(
    receipt.cwd === path.resolve(expectedRoot) && fs.realpathSync(receipt.cwd) === receipt.cwd,
    "working directory differs",
  );
  const attempt = path.dirname(receiptPath);
  requireBound(
    path.basename(attempt) === receipt.attemptToken && attempt.startsWith(`${receipt.cwd}/tmp/`),
    "attempt path differs",
  );
  requireBound(
    receipt.request.path === path.join(attempt, "request.json") &&
      receipt.observation.path === path.join(attempt, "observation.json") &&
      receipt.expectedSource.path.startsWith(`${receipt.cwd}/tmp/`) &&
      receipt.expectedProtectedRegistry.path.startsWith(`${receipt.cwd}/tmp/`),
    "admission/request path boundary differs",
  );
  return attempt;
}
