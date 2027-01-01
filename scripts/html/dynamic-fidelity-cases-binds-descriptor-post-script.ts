import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { assertCoreTextPostScriptOrder, validateFontProvenance } from "./coretext-font-provenance";
import { invalidCoreTextDescriptors } from "./dynamic-fidelity-fixture-invalid-core-text-descriptors";
import { coreTextFace } from "./dynamic-fidelity-fixture-script-real-events-evidence";
import { withDynamicFixture } from "./dynamic-fidelity-fixture-unknown-timer-diagnostic";
export function registerBindsDescriptorPostScript(): void {
  test("accepts legacy physical faces and strictly validates descriptor bounds and paths", async () => {
    await withDynamicFixture((_fixture, directory) => {
      const fontPath = path.join(directory, "font.bin");
      fs.writeFileSync(fontPath, "font bytes");
      const legacy = coreTextFace(fontPath);
      delete legacy.coreTextDescriptor;
      expect(validateFontProvenance([legacy])).toHaveLength(1);
      expect(validateFontProvenance([{ ...legacy, selectedNodeId: null }])).toHaveLength(1);
      for (const nodeId of [null, 0, -1])
        expect(() =>
          validateFontProvenance([{ ...legacy, scope: "node", selectedNodeId: nodeId }]),
        ).toThrow();
      const valid = coreTextFace(fontPath);
      expect(validateFontProvenance([valid])[0]?.coreTextDescriptor?.postScriptName).toBe(
        "Fixture-Regular",
      );
      for (const mutation of invalidCoreTextDescriptors(fontPath, directory))
        expect(() => validateFontProvenance([mutation])).toThrow();
    });
  });
  test("binds descriptor PostScript names to the selected-font order", async () => {
    await withDynamicFixture((_fixture, directory) => {
      const fontPath = path.join(directory, "font.bin");
      fs.writeFileSync(fontPath, "font bytes");
      const faces = [coreTextFace(fontPath), coreTextFace(fontPath, "Fixture-Italic")];
      const validated = validateFontProvenance(faces);
      expect(() =>
        assertCoreTextPostScriptOrder(validated, ["Fixture-Regular", "Fixture-Italic"]),
      ).not.toThrow();
      expect(() =>
        assertCoreTextPostScriptOrder(validated, ["Fixture-Italic", "Fixture-Regular"]),
      ).toThrow(/ordered selected-font request/);
      const legacy = validateFontProvenance(
        faces.map((face) => {
          const copy = { ...face };
          delete copy.coreTextDescriptor;
          return copy;
        }),
      );
      expect(() =>
        assertCoreTextPostScriptOrder(legacy, ["Legacy-Regular", "Legacy-Italic"]),
      ).not.toThrow();
    });
  });
}
