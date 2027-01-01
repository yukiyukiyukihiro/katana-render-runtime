import type { JsonValue } from "./mermaid-pair-manifest";
import { fileRecordArray, sameJsonValue } from "./native-build-receipt-current-binary-identity";
import {
  parseSnapshot,
  sameRecord,
  validateSnapshotBindings,
  verifyReviewedCodeManifest,
} from "./native-build-receipt-snapshot-bindings";
import {
  type FileRecord,
  fileRecord,
  objectValue,
  verifyFileRecord,
} from "./native-build-receipt-summary";
export function validateReceiptCodeAndSnapshots(
  root: { [key: string]: JsonValue },
  sourceFiles: FileRecord[],
  toolchain: { [key: string]: JsonValue },
  runtimeAssetPins: FileRecord[],
  cargoLock: FileRecord,
  binary: FileRecord,
): {
  codePins: FileRecord[];
  observedTools: { rtk: FileRecord; just: FileRecord; python3: FileRecord };
} {
  const codePins = fileRecordArray(root.codePins, "reviewed producer code pins");
  if (codePins.length === 0)
    throw new Error("Native build receipt has no reviewed producer code pins");
  for (const item of codePins) verifyFileRecord(item, "reviewed producer code pin");
  const reviewedCodeManifest = fileRecord(
    root.reviewedCodeManifest,
    "reviewed producer code manifest",
  );
  verifyReviewedCodeManifest(reviewedCodeManifest, codePins);
  const observedTools = validateObservationSnapshots(
    root.observationPins,
    sourceFiles,
    toolchain,
    runtimeAssetPins,
    codePins,
    reviewedCodeManifest,
    cargoLock,
    binary,
  );
  return { codePins, observedTools };
}
function validateObservationSnapshots(
  value: JsonValue | undefined,
  sourceFiles: FileRecord[],
  toolchain: { [key: string]: JsonValue },
  runtimePins: FileRecord[],
  codePins: FileRecord[],
  reviewedCodeManifest: FileRecord,
  cargoLock: FileRecord,
  binary: FileRecord,
): { rtk: FileRecord; just: FileRecord; python3: FileRecord } {
  const snapshots = objectValue(value, "build observation pins");
  const beforeRecord = fileRecord(snapshots.before, "pre-build observation snapshot");
  const afterRecord = fileRecord(snapshots.after, "post-build observation snapshot");
  verifyFileRecord(beforeRecord, "pre-build observation snapshot");
  verifyFileRecord(afterRecord, "post-build observation snapshot");
  const before = parseSnapshot(beforeRecord.path, "before");
  const after = parseSnapshot(afterRecord.path, "after");
  validateSnapshotBindings(
    before,
    "before",
    sourceFiles,
    toolchain,
    runtimePins,
    codePins,
    reviewedCodeManifest,
    cargoLock,
  );
  validateSnapshotBindings(
    after,
    "after",
    sourceFiles,
    toolchain,
    runtimePins,
    codePins,
    reviewedCodeManifest,
    cargoLock,
  );
  if (
    !sameJsonValue(before.pins, after.pins) ||
    !sameRecord(fileRecord(after.binary, "post-build snapshot binary"), binary)
  ) {
    throw new Error("Pre-build and post-build observation snapshots differ");
  }
  const beforeResolutions = objectValue(
    objectValue(before.pins, "pre-build snapshot pins").resolutions,
    "pre-build tool resolutions",
  );
  return {
    rtk: fileRecord(objectValue(beforeResolutions.rtk, "rtk resolution").actual, "rtk executable"),
    just: fileRecord(
      objectValue(beforeResolutions.just, "just resolution").actual,
      "just executable",
    ),
    python3: fileRecord(
      objectValue(beforeResolutions.python3, "python3 resolution").actual,
      "python executable",
    ),
  };
}
