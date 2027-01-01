import { expect, test } from "bun:test";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { gunzipSync } from "node:zlib";
import { readCurrentReport, sha256, storeJscpdReport } from "./duplication-check";
import { report } from "./duplication-check-fixture-cli";
export function registerArchivesCompressedProbeFinal(): void {
  test("archives compressed probe and final reports without replacing raw latest content", () => {
    const output = mkdtempSync(path.join(os.tmpdir(), "krr-dup-report-history-"));
    const latest = path.join(output, "report.json");
    const firstReport = Buffer.from(JSON.stringify(report(1)));
    const finalReport = Buffer.from(JSON.stringify(report(0)));
    writeFileSync(latest, "pre-existing final report");
    try {
      const probeSha = storeJscpdReport(output, firstReport, "probe");
      const archivedProbe = path.join(output, "reports", `${probeSha}.json.gz`);
      const compressedProbe = readFileSync(archivedProbe);
      const contentSha = sha256(firstReport);
      expect(sha256(compressedProbe)).toBe(probeSha);
      expect(probeSha).not.toBe(contentSha);
      expect(gunzipSync(compressedProbe)).toEqual(firstReport);
      expect(readFileSync(latest, "utf8")).toBe("pre-existing final report");
      expect(
        JSON.parse(readFileSync(path.join(output, "reports", "probe-latest.json"), "utf8")),
      ).toEqual({
        role: "probe",
        sha256: probeSha,
        contentSha256: contentSha,
        encoding: "gzip",
        report: `reports/${probeSha}.json.gz`,
      });

      expect(storeJscpdReport(output, firstReport, "probe")).toBe(probeSha);
      expect(readFileSync(archivedProbe)).toEqual(compressedProbe);
      expect(storeJscpdReport(output, firstReport, "final")).toBe(probeSha);
      expect(
        JSON.parse(readFileSync(path.join(output, "reports", "final-latest.json"), "utf8")),
      ).toMatchObject({ role: "final", sha256: probeSha });
      expect(readFileSync(archivedProbe)).toEqual(compressedProbe);
      const finalSha = storeJscpdReport(output, finalReport, "final");
      expect(finalSha).not.toBe(probeSha);
      expect(readFileSync(latest)).toEqual(finalReport);
      expect(gunzipSync(readFileSync(archivedProbe))).toEqual(firstReport);
      expect(gunzipSync(readFileSync(path.join(output, "reports", `${finalSha}.json.gz`)))).toEqual(
        finalReport,
      );
      expect(
        JSON.parse(readFileSync(path.join(output, "reports", "probe-latest.json"), "utf8")).role,
      ).toBe("probe");
      expect(
        JSON.parse(readFileSync(path.join(output, "reports", "final-latest.json"), "utf8")).role,
      ).toBe("final");
    } finally {
      rmSync(output, { recursive: true, force: true });
    }
  });
  test("reuses only intact gzip CAS content and rejects corrupt gzip and legacy JSON remains readable", () => {
    const output = mkdtempSync(path.join(os.tmpdir(), "krr-dup-report-corrupt-"));
    try {
      const bytes = Buffer.from(JSON.stringify(report(1)));
      const digest = storeJscpdReport(output, bytes, "probe");
      const archived = path.join(output, "reports", `${digest}.json.gz`);
      writeFileSync(archived, "corrupt gzip");
      expect(() => storeJscpdReport(output, bytes, "probe")).toThrow(
        "content-addressed compressed report is invalid",
      );
      expect(() => readCurrentReport(archived)).toThrow();

      const legacy = path.join(output, "legacy-report.json");
      writeFileSync(legacy, bytes);
      expect(readCurrentReport(legacy)).toEqual(report(1));
    } finally {
      rmSync(output, { recursive: true, force: true });
    }
  });
}
