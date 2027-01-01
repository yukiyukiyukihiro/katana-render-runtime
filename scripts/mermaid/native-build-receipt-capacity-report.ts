import path from "node:path";
import { type JsonValue, sha256 } from "./mermaid-pair-manifest";
import { integerValue, objectValue, stringValue } from "./native-build-receipt-summary";
import { capacityPolicyFields, capacityThresholdBytes } from "./native-cli-managed-input-schema";
export function digestStringRecord(record: { [key: string]: string }): string {
  const canonical = JSON.stringify(
    Object.fromEntries(
      Object.entries(record).sort(([left], [right]) => (left < right ? -1 : left > right ? 1 : 0)),
    ),
  );
  return sha256(Buffer.from(canonical, "utf8"));
}
export function validateCapacityReport(value: JsonValue | undefined, label: string, root: string) {
  const report = objectValue(value, label);
  if (
    stringValue(report.metric, `${label} metric`) !== capacityPolicyFields.metric ||
    integerValue(report.metric_version, `${label} metric version`) !==
      capacityPolicyFields.metric_version ||
    integerValue(report.baseline_bytes, `${label} baseline`) !==
      capacityPolicyFields.baseline_bytes ||
    numberValue(report.factor, `${label} factor`) !== capacityPolicyFields.factor ||
    integerValue(report.threshold_bytes, `${label} threshold`) !== capacityThresholdBytes ||
    integerValue(report.current_bytes, `${label} current bytes`) > capacityThresholdBytes ||
    report.over_capacity !== false ||
    report.metric_available !== true ||
    stringValue(report.target, `${label} target`) !== path.join(root, "target")
  ) {
    throw new Error(`${label} does not prove an under-threshold repository target`);
  }
}
function numberValue(value: JsonValue | undefined, label: string): number {
  if (typeof value !== "number" || !Number.isFinite(value)) throw new Error(`Invalid ${label}`);
  return value;
}
