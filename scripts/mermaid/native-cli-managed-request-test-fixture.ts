export const pin = { path: "/unit/file", sha256: "a".repeat(64), size: 1 };
export const capacity = {
  state: pin,
  protectedRegistry: pin,
  refs: [{ ...pin, dev: 1, ino: 2, mode: 33188 }],
  capacityPolicy: {
    metric: "unique-inode-allocated-bytes",
    metric_version: 1,
    baseline_bytes: 8053063680,
    factor: 2,
    threshold_bytes: 16106127360,
    target: "/unit/target",
  },
  environmentValue: '["/unit/file"]',
  environmentSha256: "b".repeat(64),
};
const rustToolLauncher = (name: string) => ({
  path: `/unit/${name}`,
  resolvedPath: "/unit/rustup",
  sha256: "c".repeat(64),
  resolutionArgv: ["/unit/rustup", "which", name],
});
export const request = {
  schema: "krr-native-cli-guard-request-v2",
  attemptToken: "a".repeat(64),
  cwd: "/unit",
  target: "/unit/target",
  binaryPath: "/unit/target/debug/krr",
  issuedMonotonicNs: "1",
  expiresMonotonicNs: "120000000001",
  cargo: pin,
  rustc: pin,
  cargoLauncher: rustToolLauncher("cargo"),
  rustcLauncher: rustToolLauncher("rustc"),
  sourceManifest: pin,
  sourceDigest: "a".repeat(64),
  metadata: pin,
  metadataObservation: pin,
  expectedPackage: {
    id: "unit#cli",
    name: "katana-render-runtime-cli",
    manifestPath: "/unit/crates/katana-render-runtime-cli/Cargo.toml",
  },
  expectedTarget: {
    name: "krr",
    kind: ["bin"],
    srcPath: "/unit/crates/katana-render-runtime-cli/src/main.rs",
  },
  environment: { PATH: "/unit", RUSTFLAGS: "-D warnings" },
  environmentSha256: "a".repeat(64),
  guardCodePins: [pin],
  capacityAdmission: capacity,
};
export const artifact = {
  executable: "/unit/target/debug/krr",
  fresh: true,
  filenames: ["/unit/target/debug/krr"],
  features: [],
  profile: {
    opt_level: "0",
    debuginfo: 2,
    debug_assertions: true,
    overflow_checks: true,
    test: false,
  },
  target: {
    name: "krr",
    kind: ["bin"],
    src_path: "/unit/crates/katana-render-runtime-cli/src/main.rs",
  },
};
