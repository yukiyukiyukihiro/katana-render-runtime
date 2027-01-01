import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { z } from "zod";
import { digestStringRecord, type FileRecord } from "./native-build-receipt";
import { writeFile } from "./native-classic-capture-test-fixture";
import {
  observation,
  updateAcceptedPreflightReport,
  updateCleanupPreflightReport,
  updatePreflightClosure,
  verify,
} from "./native-cli-managed-build-reader-fixture-update-capacity-evidence-report";
import { createManagedReaderFixture } from "./native-cli-managed-build-test-fixture";
export function registerLabelUpdateObserverArgv(): void {
  test("managed observer rejects a Rustup query rewritten as a direct executable call", () => {
    const f = createManagedReaderFixture();
    try {
      verify(f);
      const query = f.observation.rustupResolutionQueries[0];
      if (query === undefined) throw new Error("Rustup query fixture missing");
      const directArgv = [f.receipt.snapshotAfter.tools.cargo.path, "which", "cargo"];
      query.observation.argv = directArgv;
      const lifecycle = JSON.parse(fs.readFileSync(query.lifecycle.path, "utf8")) as {
        argv: string[];
      };
      lifecycle.argv = directArgv;
      query.lifecycle = writeFile(query.lifecycle.path, JSON.stringify(lifecycle));
      observation(f);
      expect(() => verify(f)).toThrow(/Rustup query argv/);
    } finally {
      fs.rmSync(f.root, { recursive: true, force: true });
    }
  });
  test("managed preflight rejects cleanup attempts even when all report pins agree", () => {
    const f = createManagedReaderFixture();
    try {
      updateAcceptedPreflightReport(f, (report) => {
        report.cleanup_attempts = [{ exit_code: 0, dry_run: false }];
      });
      expect(() => verify(f)).toThrow(/accepted capacity preflight includes cleanup/);
    } finally {
      fs.rmSync(f.root, { recursive: true, force: true });
    }
  });
  for (const [label, update] of [
    [
      "observer argv",
      (closure: Record<string, unknown>) => {
        closure.argv = [...z.array(z.string()).parse(closure.argv), "--unexpected"];
      },
    ],
    [
      "observer tool pin",
      (closure: Record<string, unknown>) => {
        closure.toolBefore = closure.stdout;
      },
    ],
    [
      "observer raw pin",
      (closure: Record<string, unknown>) => {
        const stdout = z.record(z.string(), z.unknown()).parse(closure.stdout);
        stdout.path = `${z.string().parse(stdout.path)}.other`;
        closure.stdout = stdout;
      },
    ],
    [
      "owner process identity",
      (closure: Record<string, unknown>, ownerPid: number) => {
        const identity = z.record(z.string(), z.unknown()).parse(closure.identity);
        identity.pid = ownerPid;
        identity.sessionId = identity.pid;
        identity.processGroupId = identity.pid;
        closure.identity = identity;
      },
    ],
    [
      "owner time boundary",
      (closure: Record<string, unknown>) => {
        closure.startedNs = "0";
      },
    ],
    [
      "environment pin",
      (closure: Record<string, unknown>) => {
        const environment = z.record(z.string(), z.string()).parse(closure.environment);
        environment.EXTRA = "changed";
        closure.environment = environment;
        closure.environmentSha256 = digestStringRecord(environment);
      },
    ],
  ] as const)
    test(`managed preflight raw-FD closure rejects ${label}`, () => {
      const f = createManagedReaderFixture();
      try {
        updatePreflightClosure(f, update);
        expect(() => verify(f)).toThrow();
      } finally {
        fs.rmSync(f.root, { recursive: true, force: true });
      }
    });
  test("managed v2 receipt binds cleanup and fresh preflight observations", () => {
    const f = createManagedReaderFixture(true);
    try {
      const preflight = JSON.parse(fs.readFileSync(f.receipt.capacityPreflight.path, "utf8")) as {
        cleanupObservation: FileRecord;
        refreshObservation: FileRecord;
      };
      expect(preflight.cleanupObservation.path).toBe(
        path.join(path.dirname(f.receiptPath), "capacity-preflight-cleanup-observation.json"),
      );
      expect(preflight.refreshObservation.path).toBe(
        path.join(path.dirname(f.receiptPath), "capacity-preflight-refresh-observation.json"),
      );
      expect(verify(f).sourceFileCount).toBe(f.receipt.snapshotAfter.source.length);
    } finally {
      fs.rmSync(f.root, { recursive: true, force: true });
    }
  });
  test("managed cleanup preflight rejects negative post-clean capacity with bound pins", () => {
    const f = createManagedReaderFixture(true);
    try {
      updateCleanupPreflightReport(f, (report) => {
        report.post_clean_bytes = -1;
      });
      expect(() => verify(f)).toThrow(/cleanup capacity preflight report differs/);
    } finally {
      fs.rmSync(f.root, { recursive: true, force: true });
    }
  });
  test("managed v2 receipt rejects a cleanup pin from a different attempt", () => {
    const f = createManagedReaderFixture(true);
    const other = createManagedReaderFixture(true);
    try {
      f.receipt.capacityPreflight = other.receipt.capacityPreflight;
      expect(() => verify(f)).toThrow(/capacity preflight evidence path differs/);
    } finally {
      fs.rmSync(f.root, { recursive: true, force: true });
      fs.rmSync(other.root, { recursive: true, force: true });
    }
  });
}
