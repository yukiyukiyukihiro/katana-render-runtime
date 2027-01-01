import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { fixture, type JsonObject, run } from "./compare-toc-evidence-fixture-destinations";
import { firstEntry, mutateReport } from "./compare-toc-evidence-fixture-mutate-report";
export function registerViewportScaleRootString(): void {
  test("accepts a complete 48-entry evidence fixture while keeping acceptance false", () => {
    const value = fixture();
    try {
      const result = run(value.args);
      if (result.exitCode !== 0)
        throw new Error(
          `${new TextDecoder().decode(result.stderr)}${new TextDecoder().decode(result.stdout)}`,
        );
      const report = JSON.parse(fs.readFileSync(path.join(value.root, "result.json"), "utf8"));
      expect(report.count).toBe(48);
      expect(report.failures).toEqual([]);
      expect(report.acceptance).toBe(false);
      expect(report.performanceVerified).toBe(false);
    } finally {
      value.cleanup();
    }
  }, 30_000);
  test("scores a different capture separately from repeated captures in the same viewport", () => {
    // WHY: この契約は画像組の識別が対象であり、実寸画像の検査は直前のテストで維持する。
    const height = 64;
    const value = fixture(height);
    try {
      const different = path.join(value.root, "different.png");
      const image = Bun.spawnSync(["magick", "-size", `1280x${height}`, "xc:black", different]);
      expect(image.exitCode).toBe(0);
      mutateReport(value.root, 1280, (report) => {
        const entry = (report.entries as JsonObject[]).at(1);
        if (entry === undefined) throw new Error("fixture entry missing");
        entry.capturePath = different;
      });
      expect(run(value.args).exitCode).toBe(0);
      const report = JSON.parse(fs.readFileSync(path.join(value.root, "result.json"), "utf8"));
      expect(report.count).toBe(48);
      expect(report.failures).toEqual([`1280x${height}@1/s11:score90`]);
    } finally {
      value.cleanup();
    }
  });
  test.each([
    [
      "viewport scale",
      (root: string) => mutateReport(root, 1280, (v) => ((v.viewport as JsonObject).scale = 2)),
    ],
    [
      "PNG dimensions",
      (root: string) =>
        mutateReport(root, 1280, (v) => (firstEntry(v).capturePath = path.join(root, "31x32.png"))),
    ],
    [
      "target top missing",
      (root: string) => mutateReport(root, 1280, (v) => delete firstEntry(v).targetTop),
    ],
    [
      "visible self declaration",
      (root: string) => mutateReport(root, 1280, (v) => (firstEntry(v).targetVisible = false)),
    ],
    [
      "target height missing",
      (root: string) => mutateReport(root, 1280, (v) => delete firstEntry(v).targetHeight),
    ],
    [
      "target entirely above viewport",
      (root: string) => mutateReport(root, 1280, (v) => (firstEntry(v).targetTop = -20)),
    ],
    [
      "pointer on viewport boundary",
      (root: string) =>
        mutateReport(root, 1280, (v) => ((firstEntry(v).pointer as JsonObject).x = 1280)),
    ],
    [
      "pointer outside viewport",
      (root: string) =>
        mutateReport(root, 1280, (v) => ((firstEntry(v).pointer as JsonObject).x = 1281)),
    ],
    [
      "required destination replacement",
      (root: string) => mutateReport(root, 1280, (v) => (firstEntry(v).destination = "unexpected")),
    ],
  ] as const)("rejects %s evidence", (_name, mutate) => {
    const value = fixture();
    try {
      if (_name === "PNG dimensions") {
        const image = Bun.spawnSync([
          "magick",
          "-size",
          "31x32",
          "xc:white",
          path.join(value.root, "31x32.png"),
        ]);
        expect(image.exitCode).toBe(0);
      }
      mutate(value.root);
      expect(run(value.args).exitCode).not.toBe(0);
    } finally {
      value.cleanup();
    }
  });
  test("rejects a binary SHA mismatch before reading evidence", () => {
    const value = fixture();
    try {
      const args = [...value.args];
      args[args.indexOf("--binary-sha256") + 1] = "0".repeat(64);
      expect(run(args).exitCode).not.toBe(0);
    } finally {
      value.cleanup();
    }
  });
  test("rejects a manifest that repeats an unrelated report", () => {
    const value = fixture();
    try {
      const file = path.join(value.root, "manifest.json");
      const manifest = JSON.parse(fs.readFileSync(file, "utf8")) as JsonObject;
      const cases = manifest.cases as JsonObject[];
      const first = cases.at(0);
      if (first === undefined) throw new Error("fixture manifest is empty");
      manifest.cases = [first, first, first];
      fs.writeFileSync(file, JSON.stringify(manifest));
      expect(run(value.args).exitCode).not.toBe(0);
    } finally {
      value.cleanup();
    }
  });
}
