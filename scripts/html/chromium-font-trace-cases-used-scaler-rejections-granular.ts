import { expect, test } from "bun:test";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { readChromiumFontTrace } from "./chromium-font-trace";
import { descriptorCases } from "./chromium-font-trace-descriptorcases";
import { sessionId, traceRejection } from "./chromium-font-trace-fixture-capture-binding";
import { scalerInputs } from "./chromium-font-trace-scaler-inputs";
import { variationCases } from "./chromium-font-trace-variationcases";
export function registerUsedScalerRejectionsGranular(): void {
  test("used scaler rejections are granular and redact trace values", () => {
    const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "krr-font-trace-")));
    try {
      const inputs = scalerInputs(root);
      const { fontPath } = inputs;
      const cases = [...descriptorCases(inputs), ...variationCases(inputs)];
      for (const fixture of cases) {
        if ("ok" in fixture && fixture.ok) {
          const tracePath = path.join(root, `${fixture.name}.json`);
          const trace = JSON.stringify({ traceEvents: fixture.events });
          fs.writeFileSync(tracePath, trace);
          const traceSha256 = createHash("sha256").update(trace).digest("hex");
          expect(
            readChromiumFontTrace({ tracePath, traceSha256, sessionId }).instances,
          ).toHaveLength(1);
          continue;
        }
        const message = traceRejection(root, fixture.name, fixture.events);
        expect(message).toBe(`used strike has no joined scaler: ${fixture.code}`);
        expect(message).not.toContain(root);
        expect(message).not.toContain(fontPath);
        expect(message).not.toContain("Fixture-Regular");
        expect(message).not.toContain("1196445523");
      }
    } finally {
      fs.rmSync(root, { recursive: true, force: true });
    }
  });
}
