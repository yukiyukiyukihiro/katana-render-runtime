import type { CaptureFixture } from "./native-classic-capture-test-fixture";
export function fieldCases(
  fields: Record<string, unknown>,
  target: (f: CaptureFixture) => object = (f) => f.envelope.capture,
): Array<[string, (f: CaptureFixture) => void]> {
  return Object.entries(fields).map(([key, value]) => [
    key,
    (f) => {
      Object.assign(target(f), { [key]: value });
    },
  ]);
}
