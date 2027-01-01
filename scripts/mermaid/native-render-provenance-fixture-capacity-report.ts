import path from "node:path";
import type { FileRecord } from "./native-build-receipt";
import { recordFile } from "./native-render-provenance-fixture-capacity-protection";
export function capacityReport(repository: string) {
  return {
    metric: "unique-inode-allocated-bytes",
    metric_version: 1,
    baseline_bytes: 8053063680,
    factor: 2,
    threshold_bytes: 16106127360,
    current_bytes: 1024,
    over_capacity: false,
    metric_available: true,
    target: path.join(repository, "target"),
  };
}
export function sortedRecords(filePaths: string[]): FileRecord[] {
  return filePaths
    .map(recordFile)
    .sort((left, right) =>
      Buffer.compare(Buffer.from(left.path, "utf8"), Buffer.from(right.path, "utf8")),
    );
}
