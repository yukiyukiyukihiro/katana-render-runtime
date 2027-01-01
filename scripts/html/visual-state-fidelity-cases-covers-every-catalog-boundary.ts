import { expect, test } from "bun:test";
import { INPUT_STATE_OPERATIONS } from "./visual-state-fidelity";
export function registerCoversEveryCatalogBoundary(): void {
  test("covers every catalog boundary state with an executable operation", () => {
    expect(INPUT_STATE_OPERATIONS).toEqual([
      "empty",
      "filled",
      "selected",
      "expanded",
      "disabled",
      "focus-visible",
    ]);
  });
}
