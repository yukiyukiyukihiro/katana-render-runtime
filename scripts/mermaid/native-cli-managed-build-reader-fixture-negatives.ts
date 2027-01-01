import fs from "node:fs";
import path from "node:path";
import { digestStringRecord } from "./native-build-receipt";
import { writeFile } from "./native-classic-capture-test-fixture";
import { duplicateManagedFixtureJson } from "./native-cli-managed-build-input-test-fixture";
import {
  type Fixture,
  observation,
} from "./native-cli-managed-build-reader-fixture-update-capacity-evidence-report";
export const negatives: Array<[string, (fixture: Fixture) => void, RegExp]> = [
  [
    "current Git-visible input set grows",
    (f) => fs.writeFileSync(path.join(f.root, "additional.rs"), "new source"),
    /differs from current tracked source/,
  ],
  [
    "noncanonical request alias before reading",
    (f) => {
      f.receipt.request.path = `${path.dirname(f.receiptPath)}/../${f.receipt.attemptToken}/request.json`;
    },
    /admission\/request path boundary/,
  ],
  [
    "selected tool bytes drift",
    (f) => fs.appendFileSync(f.receipt.snapshotAfter.tools.cargo.path, "changed"),
    /managed input changed/,
  ],
  [
    "current Rust facts host receipt bytes drift",
    (f) => fs.appendFileSync(f.receipt.hostPrebuild.receipt.path, "changed"),
    /managed Rust facts host receipt changed/,
  ],
  [
    "saved capacity baseline is raised with a current physical pin",
    (f) => {
      const pin = f.receipt.snapshotAfter.capacityAdmission.state;
      const state = JSON.parse(fs.readFileSync(pin.path, "utf8")) as { [key: string]: unknown };
      state.baseline_bytes = 8053063681;
      const current = writeFile(pin.path, JSON.stringify(state));
      f.receipt.snapshotBefore.capacityAdmission.state = current;
      f.receipt.snapshotAfter.capacityAdmission.state = current;
    },
    /baseline_bytes/,
  ],
  [
    "unsupported Cargo environment is added with matching endpoint digest",
    (f) => {
      for (const snapshot of [f.receipt.snapshotBefore, f.receipt.snapshotAfter]) {
        snapshot.environment.RUSTC = "/unadmitted/compiler";
        snapshot.environmentSha256 = digestStringRecord(snapshot.environment);
      }
    },
    /unsupported Cargo environment/,
  ],
  ...(
    [
      ["CARGO", "cargo"],
      ["CARGO_BUILD_JOBS", "3"],
      ["TEST_THREADS", "0"],
    ] as const
  ).map(([key, value]): [string, (fixture: Fixture) => void, RegExp] => [
    `incorrect ${key} with matching endpoint digest`,
    (f) => {
      for (const snapshot of [f.receipt.snapshotBefore, f.receipt.snapshotAfter]) {
        snapshot.environment[key] = value;
        snapshot.environmentSha256 = digestStringRecord(snapshot.environment);
      }
    },
    /Just (Cargo|concurrency) export/,
  ]),
  [
    "capacity crosses fixed threshold with current raw pin",
    (f) => {
      const pin = f.observation.capacityBefore;
      const report = JSON.parse(fs.readFileSync(pin.path, "utf8")) as { [key: string]: unknown };
      report.current_bytes = 16106127361;
      f.observation.capacityBefore = writeFile(pin.path, JSON.stringify(report));
      observation(f);
    },
    /under-threshold repository target/,
  ],
  [
    "changed current source bytes",
    (f) =>
      fs.appendFileSync(
        path.join(f.root, "crates/katana-render-runtime-cli/src/main.rs"),
        "changed",
      ),
    /managed current source changed/,
  ],
  [
    "nonce moved to another attempt",
    (f) => {
      f.receipt.attemptToken = "a".repeat(64);
    },
    /attempt path differs/,
  ],
  [
    "Cargo PID aliases metadata owner",
    (f) => {
      f.observation.ownedCargo.pid = 101;
      observation(f);
    },
    /Cargo PID\/group\/time/,
  ],
  [
    "Cargo group leaves outer owner",
    (f) => {
      f.observation.ownedCargo.processGroupId = 103;
      observation(f);
    },
    /Cargo PID\/group\/time/,
  ],
  [
    "current protected reference changed",
    (f) =>
      fs.appendFileSync(f.receipt.snapshotAfter.capacityAdmission.refs[0]?.path ?? "", "changed"),
    /protected reference changed/,
  ],
  [
    "required configuration inventory omitted",
    (f) => {
      f.observation.pinsBefore.unsupportedCargoConfigsAbsent = [];
      f.observation.pinsAfter.unsupportedCargoConfigsAbsent = [];
      observation(f);
    },
    /configuration absence inventory/,
  ],
  [
    "outer group closure false with current lifecycle hash",
    (f) => {
      const lifecycle = JSON.parse(fs.readFileSync(f.receipt.buildLifecycle.path, "utf8")) as {
        [key: string]: unknown;
      };
      lifecycle.groupClosed = false;
      f.receipt.buildLifecycle = writeFile(
        f.receipt.buildLifecycle.path,
        JSON.stringify(lifecycle),
      );
    },
    /groupClosed/,
  ],
  [
    "outer build environment loses request SHA",
    (f) => {
      delete f.receipt.buildObservation.environment.KRR_NATIVE_CLI_GUARD_REQUEST_SHA256;
    },
    /exact outer Just environment/,
  ],
  [
    "otherwise valid Cargo artifact has boolean features",
    (f) => {
      f.observation.artifact.features = true;
      f.observation.ownedCargo.stdout = writeFile(
        f.observation.ownedCargo.stdout.path,
        `${JSON.stringify(f.observation.artifact)}\n${JSON.stringify(f.observation.buildFinished)}\n`,
      );
      observation(f);
    },
    /features/,
  ],
  [
    "escaped duplicate features in physical raw Cargo event",
    (f) => {
      const raw = JSON.stringify(f.observation.artifact);
      f.observation.ownedCargo.stdout = writeFile(
        f.observation.ownedCargo.stdout.path,
        `${duplicateManagedFixtureJson(raw, "features", true)}\n${JSON.stringify(f.observation.buildFinished)}\n`,
      );
      observation(f);
    },
    /Duplicate managed JSON key: features/,
  ],
  [
    "build-finished is not the terminal event",
    (f) => {
      f.observation.ownedCargo.stdout = writeFile(
        f.observation.ownedCargo.stdout.path,
        `${JSON.stringify(f.observation.artifact)}\n${JSON.stringify(f.observation.buildFinished)}\n${JSON.stringify({ reason: "compiler-message", success: true })}\n`,
      );
      observation(f);
    },
    /terminal success/,
  ],
];
