import { expect, setDefaultTimeout, test } from "bun:test";
import { controlManifest } from "./native-cli-managed-build-reader-fixture-update-capacity-evidence-report";
import { parseManagedControlManifest } from "./native-cli-managed-inputs";
export function registerNameValueObjectEntries(): void {
  // 一部のケースは実Gitで正常系と改変後を照合し、ローカル観測で10秒を超えた。
  setDefaultTimeout(15_000);
  for (const [name, value] of Object.entries({
    unknown: { ...controlManifest, unexpected: true },
    schema: { ...controlManifest, schema: "other" },
    empty: { ...controlManifest, control: [] },
    duplicate: {
      ...controlManifest,
      control: [...controlManifest.control.slice(0, -1), controlManifest.control[0]],
    },
    absolute: { ...controlManifest, control: ["/tmp/escape", ...controlManifest.control.slice(1)] },
    traversal: {
      ...controlManifest,
      control: ["scripts/../escape", ...controlManifest.control.slice(1)],
    },
    "windows drive": {
      ...controlManifest,
      control: ["C:/escape", ...controlManifest.control.slice(1)],
    },
    backslash: {
      ...controlManifest,
      control: ["scripts\\escape", ...controlManifest.control.slice(1)],
    },
    "missing self": {
      ...controlManifest,
      control: [
        ...controlManifest.control.filter(
          (name) => name !== "scripts/mermaid/native-cli-managed-control-inputs.json",
        ),
        "scripts/mermaid/other.json",
      ],
    },
  }))
    test(`managed control manifest rejects ${name}`, () => {
      expect(() => parseManagedControlManifest(JSON.stringify(value))).toThrow();
    });
  test("managed control manifest rejects duplicate JSON keys", () => {
    expect(() =>
      parseManagedControlManifest(
        '{"schema":"krr-native-cli-managed-control-inputs-v1","schema":"other"}',
      ),
    ).toThrow();
  });
}
