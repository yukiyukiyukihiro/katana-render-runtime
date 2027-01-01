import type { JsonValue } from "./mermaid-pair-manifest";
import { timingNegatives } from "./native-render-provenance-capacity-timing";
import {
  type createCapacityProtectionFixture,
  requireFirst,
  rewriteCapacityRegistry,
} from "./native-render-provenance-fixture-capacity-protection";
export const capacityProtectionNegatives: [
  string,
  (fixture: ReturnType<typeof createCapacityProtectionFixture>) => void,
][] = [
  [
    "registry count missing",
    (f) => {
      rewriteCapacityRegistry(f, (r) => {
        delete r.physicalRefCount;
      });
    },
  ],
  ...[
    ["zero", 0],
    ["negative", -1],
    ["fractional", 1.5],
    ["unsafe integer", Number.MAX_SAFE_INTEGER + 1],
  ].map(
    ([label, count]) =>
      [
        `registry count ${label}`,
        (f: ReturnType<typeof createCapacityProtectionFixture>) => {
          rewriteCapacityRegistry(f, (r) => {
            r.physicalRefCount = count as number;
          });
        },
      ] as [string, (fixture: ReturnType<typeof createCapacityProtectionFixture>) => void],
  ),
  [
    "registry wrong physical count with current SHA",
    (f) => {
      rewriteCapacityRegistry(f, (r) => {
        r.physicalRefCount = 32;
      });
    },
  ],
  [
    "registry wrong schema with current SHA",
    (f) => {
      rewriteCapacityRegistry(f, (r) => {
        r.schema = "unreviewed";
      });
    },
  ],
  [
    "registry duplicate refs with current SHA",
    (f) => {
      f.proof.refsBefore = Array(34).fill(requireFirst(f.refs, "capacity fixture refs"));
      f.proof.refsAfter = structuredClone(f.proof.refsBefore);
      rewriteCapacityRegistry(f, (r) => {
        const rows = r.refs as JsonValue[];
        r.refs = Array(34).fill(requireFirst(rows, "capacity registry refs"));
      });
    },
  ],
  [
    "registry order mismatch with current SHA",
    (f) => {
      rewriteCapacityRegistry(f, (r) => {
        r.refs = [...(r.refs as JsonValue[])].reverse();
      });
    },
  ],
  [
    "unsupported schema",
    (f) => {
      f.proof.schema = "unreviewed";
    },
  ],
  [
    "wrong physical count",
    (f) => {
      f.proof.refCount = 32;
    },
  ],
  [
    "proof count differs from registry",
    (f) => {
      f.proof.refCount = 33;
    },
  ],
  [
    "refs before count differs from registry",
    (f) => {
      f.proof.refsBefore = (f.proof.refsBefore as JsonValue[]).slice(1);
      f.proof.refsAfter = structuredClone(f.proof.refsBefore);
    },
  ],
  [
    "refs after count differs from registry",
    (f) => {
      f.proof.refsAfter = (f.proof.refsAfter as JsonValue[]).slice(1);
    },
  ],
  [
    "missing parent observation",
    (f) => {
      delete f.proof.parentEnvironmentValue;
    },
  ],
  [
    "parent mismatch",
    (f) => {
      f.proof.parentEnvironmentValue = "[]";
    },
  ],
  [
    "noncanonical environment JSON",
    (f) => {
      f.proof.environmentValue = ` ${f.environmentValue}`;
    },
  ],
  [
    "wrong environment SHA",
    (f) => {
      f.proof.environmentSha256 = "0".repeat(64);
    },
  ],
  ...timingNegatives,
];
