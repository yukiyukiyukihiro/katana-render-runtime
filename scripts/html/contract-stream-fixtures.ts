import fs from "node:fs";

export const nativeUnitCaller = "scripts/mermaid/native-cli-process_test.ts";

export const nativeUnitWrapper = "scripts/mermaid/native-cli-process.ts";

export function actualNativeUnitSources() {
  const helpers = [
    "native-cli-process-cases-missing-binary-closes",
    "native-cli-process-cases-two-isolated-temporary",
    "native-cli-process-fixture-stream-descriptors",
  ].map((base) => `scripts/mermaid/${base}.ts`);
  return {
    helpers: Object.fromEntries(helpers.map((file) => [file, fs.readFileSync(file, "utf8")])),
    caller: fs.readFileSync(nativeUnitCaller, "utf8"),
    wrapper: fs.readFileSync(nativeUnitWrapper, "utf8"),
  };
}
