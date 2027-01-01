import {
  changePin,
  directory,
  objectSchema,
  objectsSchema,
} from "./runtime-mathjax-audit-evidence-fixture-current-receipt";
export const mutations: readonly [string, (value: Record<string, unknown>) => void][] = [
  [
    "schema",
    (value) => {
      value.schema = "forged";
    },
  ],
  [
    "unfinished acquisition",
    (value) => {
      value.status = "running";
    },
  ],
  [
    "unknown envelope field",
    (value) => {
      value.cachedSuccess = true;
    },
  ],
  [
    "producer argv",
    (value) => {
      value.argv = [];
    },
  ],
  [
    "foreign root",
    (value) => {
      value.root = directory;
    },
  ],
  [
    "foreign producer directory",
    (value) => {
      value.directory = directory;
    },
  ],
  [
    "tool version",
    (value) => {
      value.bunVersion = "forged";
    },
  ],
  [
    "environment",
    (value) => {
      value.environment = { BIOME_BINARY: "forged" };
    },
  ],
  ["before source pin", (value) => changePin(value, "inputsBefore")],
  ["after source pin", (value) => changePin(value, "inputsAfter")],
  [
    "current source pin",
    (value) => {
      changePin(value, "inputsBefore");
      changePin(value, "inputsAfter");
    },
  ],
  [
    "input inventory omission",
    (value) => {
      value.inputsBefore = objectsSchema.parse(value.inputsBefore).slice(1);
      value.inputsAfter = objectsSchema.parse(value.inputsAfter).slice(1);
    },
  ],
  [
    "duplicate input inventory",
    (value) => {
      const records = objectsSchema.parse(value.inputsAfter);
      value.inputsBefore = [...records, records[0]];
      value.inputsAfter = [...records, records[0]];
    },
  ],
  [
    "missing artifact",
    (value) => {
      value.artifacts = objectsSchema.parse(value.artifacts).slice(1);
    },
  ],
  [
    "artifact order",
    (value) => {
      value.artifacts = objectsSchema.parse(value.artifacts).reverse();
    },
  ],
  ["physical report/map/config pin", (value) => changePin(value, "artifacts")],
  [
    "owned diagnostic argv",
    (value) => {
      const invocation = objectSchema.parse(value.owned);
      invocation.argv = [];
      value.owned = invocation;
    },
  ],
  [
    "Unicode diagnostic argv",
    (value) => {
      const invocation = objectSchema.parse(value.unicode);
      invocation.argv = [];
      value.unicode = invocation;
    },
  ],
  [
    "failed owned diagnostic exit",
    (value) => {
      const invocation = objectSchema.parse(value.owned);
      invocation.exit = 17;
      value.owned = invocation;
    },
  ],
  [
    "fabricated Unicode empty result",
    (value) => {
      const invocation = objectSchema.parse(value.unicode);
      invocation.exit = 0;
      value.unicode = invocation;
    },
  ],
  [
    "owned diagnostic input",
    (value) => {
      const invocation = objectSchema.parse(value.owned);
      invocation.codeSha256 = "0".repeat(64);
      value.owned = invocation;
    },
  ],
  [
    "Unicode diagnostic input",
    (value) => {
      const invocation = objectSchema.parse(value.unicode);
      invocation.codeSha256 = "0".repeat(64);
      value.unicode = invocation;
    },
  ],
  [
    "unknown diagnostic invocation field",
    (value) => {
      const invocation = objectSchema.parse(value.owned);
      invocation.timeout = 10000;
      value.owned = invocation;
    },
  ],
];
