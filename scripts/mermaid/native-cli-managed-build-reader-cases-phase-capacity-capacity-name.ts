import { expect, test } from "bun:test";
import fs from "node:fs";
import { capacityData } from "./native-cli-managed-build-reader-fixture-capacity-data";
import { verify } from "./native-cli-managed-build-reader-fixture-update-capacity-evidence-report";
import { createManagedReaderFixture } from "./native-cli-managed-build-test-fixture";
export function registerPhaseCapacityCapacityName(): void {
  for (const phase of ["capacityBefore", "capacityAfter"] as const) {
    for (const [name, change] of [
      [
        "missing available metric",
        (r: Record<string, unknown>) => {
          delete r.metric_available;
        },
      ],
      [
        "unavailable metric",
        (r: Record<string, unknown>) => {
          r.metric_available = false;
        },
      ],
      [
        "different metric",
        (r: Record<string, unknown>) => {
          r.metric = "logical-bytes";
        },
      ],
      [
        "different metric version",
        (r: Record<string, unknown>) => {
          r.metric_version = 2;
        },
      ],
      [
        "raised baseline",
        (r: Record<string, unknown>) => {
          r.baseline_bytes = 8053063681;
        },
      ],
      [
        "raised factor",
        (r: Record<string, unknown>) => {
          r.factor = 3;
        },
      ],
      [
        "raised threshold",
        (r: Record<string, unknown>) => {
          r.threshold_bytes = 16106127361;
        },
      ],
      [
        "over threshold",
        (r: Record<string, unknown>) => {
          r.current_bytes = 16106127361;
        },
      ],
      [
        "negative measurement",
        (r: Record<string, unknown>) => {
          r.current_bytes = -1;
        },
      ],
      [
        "over-capacity claim",
        (r: Record<string, unknown>) => {
          r.over_capacity = true;
        },
      ],
      [
        "different target",
        (r: Record<string, unknown>) => {
          r.target = `${r.target}/other`;
        },
      ],
      [
        "different state",
        (r: Record<string, unknown>) => {
          r.state = `${r.state}.other`;
        },
      ],
    ] as const)
      test(`managed ${phase} rejects ${name} with a current raw pin`, () => {
        const f = createManagedReaderFixture();
        try {
          capacityData(f, phase, change);
          expect(() => verify(f)).toThrow();
        } finally {
          fs.rmSync(f.root, { recursive: true, force: true });
        }
      });
    test(`managed ${phase} rejects raw bytes changed after its source pin`, () => {
      const f = createManagedReaderFixture();
      try {
        fs.appendFileSync(f.observation[phase].path, "\n");
        expect(() => verify(f)).toThrow(/artifact role changed/);
      } finally {
        fs.rmSync(f.root, { recursive: true, force: true });
      }
    });
  }
  for (const [field, value] of [
    ["removed", [{}]],
    ["cleanup_status", "completed"],
    ["actual_removed_bytes", 1],
    ["post_clean_bytes", 1],
    ["remaining_over_capacity", true],
    ["baseline_eligible", true],
  ] as const)
    test(`managed before execution rejects changed ${field}`, () => {
      const f = createManagedReaderFixture();
      try {
        capacityData(f, "capacityBefore", (report) => {
          report[field] = value;
        });
        expect(() => verify(f)).toThrow();
      } finally {
        fs.rmSync(f.root, { recursive: true, force: true });
      }
    });
}
