import fs from "node:fs";
import path from "node:path";
import {
  capacityObject,
  type createCapacityProtectionFixture,
  requireFirst,
} from "./native-render-provenance-fixture-capacity-protection";
export const timingNegatives: [
  string,
  (fixture: ReturnType<typeof createCapacityProtectionFixture>) => void,
][] = [
  [
    "build token mismatch",
    (f) => {
      f.proof.attemptToken = "other";
    },
  ],
  [
    "before after build start",
    (f) => {
      f.proof.beforeNs = "101";
    },
  ],
  [
    "end before build completion",
    (f) => {
      f.proof.afterNs = "149";
    },
  ],
  [
    "raised threshold",
    (f) => {
      capacityObject(f.proof.capacityPolicy).threshold_bytes = 16106127361;
    },
  ],
  [
    "wrong baseline",
    (f) => {
      capacityObject(f.proof.capacityPolicy).baseline_bytes = 1;
    },
  ],
  [
    "wrong capacity target",
    (f) => {
      capacityObject(f.proof.capacityPolicy).target = f.root;
    },
  ],
  [
    "missing refs end",
    (f) => {
      delete f.proof.refsAfter;
    },
  ],
  [
    "different refs end",
    (f) => {
      f.proof.refsAfter = [];
    },
  ],
  [
    "registry identity end drift",
    (f) => {
      capacityObject(f.proof.registryAfter).inode = 0;
    },
  ],
  [
    "physical mode drift",
    (f) => {
      const ref = requireFirst(f.refs, "capacity fixture refs");
      fs.chmodSync(ref.path, ref.mode === 0o600 ? 0o644 : 0o600);
    },
  ],
  [
    "physical bytes drift",
    (f) => {
      fs.appendFileSync(requireFirst(f.refs, "capacity fixture refs").path, "changed");
    },
  ],
  [
    "replaced inode with same bytes",
    (f) => {
      const ref = requireFirst(f.refs, "capacity fixture refs");
      const replacement = path.join(f.root, "replacement");
      fs.writeFileSync(replacement, fs.readFileSync(ref.path));
      fs.renameSync(replacement, ref.path);
    },
  ],
  [
    "symlink reference",
    (f) => {
      const ref = requireFirst(f.refs, "capacity fixture refs");
      const moved = path.join(f.root, "moved-ref");
      fs.renameSync(ref.path, moved);
      fs.symlinkSync(moved, ref.path);
    },
  ],
  [
    "registry contents drift",
    (f) => {
      fs.appendFileSync(f.registryPath, " ");
    },
  ],
  [
    "outer parent env mismatch",
    (f) => {
      capacityObject(f.build.environment).CARGO_CAPACITY_PROTECTED_REFS = "[]";
    },
  ],
  [
    "request outer env mismatch",
    (f) => {
      capacityObject(f.request.buildEnvironment).CARGO_CAPACITY_PROTECTED_REFS = "[]";
    },
  ],
  [
    "request Cargo env mismatch",
    (f) => {
      capacityObject(f.request.environment).CARGO_CAPACITY_PROTECTED_REFS = "[]";
    },
  ],
  [
    "actual Cargo env missing",
    (f) => {
      delete capacityObject(capacityObject(f.artifact.ownedCargo).environment)
        .CARGO_CAPACITY_PROTECTED_REFS;
    },
  ],
  [
    "request pins missing",
    (f) => {
      delete capacityObject(f.request.pins).capacityProtection;
    },
  ],
  [
    "Cargo before pins missing",
    (f) => {
      delete capacityObject(f.artifact.pinsBefore).capacityProtection;
    },
  ],
  [
    "Cargo end pins missing",
    (f) => {
      delete capacityObject(f.artifact.pinsAfter).capacityProtection;
    },
  ],
];
