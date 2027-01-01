import { randomUUID } from "node:crypto";
import type { DynamicViewport, KrrDynamicCapture } from "./dynamic-fidelity-capture-krr-state";
import { readKrrDynamicCapture } from "./dynamic-fidelity-krr-capture";
import { sha256File } from "./reference-capture";
export function captureKrrCatalogCondition(
  binary: string,
  fixture: string,
  expression: string,
  output: string,
  request: {
    conditionId: string;
    caseId: string;
    state: string;
    operationKind: string;
    targetSelector?: string;
    viewport: DynamicViewport & { scale: number };
  },
): KrrDynamicCapture {
  const sourceSha256 = sha256File(fixture);
  const binarySha256 = sha256File(binary);
  const nonce = randomUUID();
  const operation = {
    schema: "krr-html84-operation-v1",
    conditionId: request.conditionId,
    caseId: request.caseId,
    boundaryState: request.state,
    operationKind: request.operationKind,
    viewport: request.viewport,
    ...(request.targetSelector ? { targetSelector: request.targetSelector } : {}),
  };
  const result = Bun.spawnSync(
    [binary, "writes_fixture_feature_state_interactive", "--nocapture"],
    {
      env: {
        ...process.env,
        KRR_HTML_FEATURE_INPUT: fixture,
        KRR_HTML_FEATURE_EXPRESSION: expression,
        KRR_HTML_FEATURE_NONCE: nonce,
        KRR_HTML_FEATURE_CASE: request.caseId,
        KRR_HTML_FEATURE_BINARY_SHA256: binarySha256,
        KRR_HTML_FEATURE_WIDTH: String(request.viewport.width),
        KRR_HTML_FEATURE_HEIGHT: String(request.viewport.height),
        KRR_HTML_FEATURE_OUTPUT: output,
        KRR_HTML_FEATURE_OPERATION_JSON: JSON.stringify(operation),
      },
    },
  );
  if (result.exitCode !== 0)
    throw new Error(
      new TextDecoder().decode(result.stdout) + new TextDecoder().decode(result.stderr),
    );
  if (sha256File(binary) !== binarySha256) throw new Error("Catalog probe binary changed");
  if (sha256File(fixture) !== sourceSha256) throw new Error("Catalog fixture changed");
  if (!new TextDecoder().decode(result.stdout).includes("test result: ok. 1 passed"))
    throw new Error("Catalog diagnostic did not execute exactly one test");
  return readKrrDynamicCapture(output, {
    ...request,
    nonce,
    sourceSha256,
    binarySha256,
  });
}
