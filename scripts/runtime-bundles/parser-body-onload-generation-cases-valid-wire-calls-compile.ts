import { expect, test } from "bun:test";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { directory, root } from "./parser-body-onload-generation-fixture-options";
export function registerValidWireCallsCompile(): void {
  test("valid wire calls compile while wrong op/NodeId/arguments/DOM references fail", () => {
    const temporary = fs.mkdtempSync(path.join(os.tmpdir(), "krr-parser-types-"));
    try {
      fs.copyFileSync(
        path.join(directory, "host_parser_onload.d.ts"),
        path.join(temporary, "host.d.ts"),
      );
      fs.writeFileSync(
        path.join(temporary, "tsconfig.json"),
        JSON.stringify({
          compilerOptions: {
            target: "ES2024",
            lib: ["ES2024"],
            types: [],
            strict: true,
            noEmit: true,
          },
          files: ["host.d.ts", "input.ts"],
        }),
      );
      const cases = [
        {
          code: '__krrNativeDom("querySelector", "body"); __krrNativeDom("getAttribute", undefined, "onload"); __krrNativeDom("setAttribute", "17", "onload", "");',
          valid: true,
        },
        { code: '__krrNativeDom("removeChild", "17");', valid: false },
        { code: '__krrNativeDom("getAttribute", 17, "onload");', valid: false },
        { code: '__krrNativeDom("getAttribute", 17n, "onload");', valid: false },
        { code: '__krrNativeDom("setAttribute", "17", "onload", undefined);', valid: false },
        { code: 'const id: string = __krrNativeDom("querySelector", "body");', valid: false },
        { code: "document.body; const node: HTMLElement = window;", valid: false },
      ];
      for (const sample of cases) {
        fs.writeFileSync(path.join(temporary, "input.ts"), sample.code);
        const result = spawnSync(
          "bunx",
          ["--no-install", "tsc", "--noEmit", "-p", path.join(temporary, "tsconfig.json")],
          { cwd: root, encoding: "utf8" },
        );
        if (result.error) throw result.error;
        expect(result.status === 0).toBe(sample.valid);
        if (!sample.valid) expect(result.stdout).toContain("error TS");
      }
    } finally {
      fs.rmSync(temporary, { recursive: true, force: true });
    }
  });
}
