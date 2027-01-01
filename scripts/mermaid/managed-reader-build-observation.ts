import type { buildArtifacts } from "./managed-reader-build-artifacts";
import { managedObservationSchema } from "./native-cli-managed-build-schema";
export function buildObservation(context: ReturnType<typeof buildArtifacts>) {
  const {
    owned,
    snapshot,
    tool,
    environment,
    source,
    guardCodePins,
    capacity,
    absentConfigs,
    policy,
    token,
    requestPin,
    sourcePin,
    metadataPin,
    metadataObservation,
    expectedPackage,
    expectedTarget,
    json,
    cargo,
    binary,
    artifact,
    finished,
  } = context;
  const rustupResolutionQueries = (["cargo", "rustc"] as const).flatMap((name, index) => [
    owned(
      "tool-query",
      `rustup-${name}`,
      [snapshot.toolLaunchers[name].resolvedPath, "which", name],
      108 + index,
      `probe-rustup-${name}`,
      `${tool(name).path}\n`,
    ),
    owned(
      "tool-query",
      `rustup-${name}-after`,
      [snapshot.toolLaunchers[name].resolvedPath, "which", name],
      110 + index,
      `probe-rustup-${name}`,
      `${tool(name).path}\n`,
      environment,
      { startedNs: "46", endedNs: "48" },
    ),
  ]);
  const justLauncher = snapshot.toolLaunchers.just;
  const justResolutionQueries =
    justLauncher === undefined
      ? undefined
      : [
          owned(
            "tool-query",
            "just-resolution-before",
            [tool("rtk").path, "proxy", ...justLauncher.resolutionArgv],
            112,
            "probe-just-resolution",
            tool("just").path,
            environment,
            { startedNs: "5", endedNs: "8" },
          ),
          owned(
            "tool-query",
            "just-resolution-after",
            [tool("rtk").path, "proxy", ...justLauncher.resolutionArgv],
            113,
            "probe-just-resolution",
            `${tool("just").path}\n`,
            environment,
            { startedNs: "60", endedNs: "63" },
          ),
        ];
  const pins = {
    source: source.files,
    cargo: tool("cargo"),
    rustc: tool("rustc"),
    cargoLauncher: snapshot.toolLaunchers.cargo,
    rustcLauncher: snapshot.toolLaunchers.rustc,
    guardCodePins,
    capacityAdmission: capacity,
    rustupSelectedRustc: tool("rustc"),
    unsupportedCargoConfigsAbsent: absentConfigs,
  };
  const measurement = {
    ...policy,
    state: capacity.state.path,
    current_bytes: 1,
    over_capacity: false,
    metric_available: true,
  };
  const report = {
    ...measurement,
    removed: [],
    cleanup_attempts: [],
    cleanup_status: "not-needed",
    actual_removed_bytes: 0,
    post_clean_bytes: null,
    remaining_over_capacity: false,
    baseline_eligible: false,
  };
  const observation = managedObservationSchema.parse({
    schema: "krr-native-cli-guard-observation-v2",
    status: "cargo-completed",
    diagnosticOnly: true,
    accepted: false,
    attemptToken: token,
    request: requestPin,
    sourceManifest: sourcePin,
    sourceDigest: source.digest,
    metadata: metadataPin,
    metadataObservation,
    expectedPackage,
    expectedTarget,
    cargo: tool("cargo"),
    rustc: tool("rustc"),
    cargoLauncher: snapshot.toolLaunchers.cargo,
    rustcLauncher: snapshot.toolLaunchers.rustc,
    rustupResolutionQueries,
    guardCodePins,
    pinsBefore: pins,
    pinsAfter: pins,
    capacityBefore: json(`tmp/${token}/capacity.before.json`, report),
    capacityAfter: json(`tmp/${token}/capacity.after.json`, measurement),
    capacityProtection: capacity,
    ownedCargo: cargo,
    binaryBefore: null,
    binaryAfter: binary,
    artifact,
    buildFinished: finished,
    errors: [],
    externalGroupClosureRequired: true,
    scope: "synthetic reader unit graph; not native execution",
  });
  const observationPin = json(`tmp/${token}/observation.json`, observation);

  return { ...context, justResolutionQueries, observation, observationPin };
}
