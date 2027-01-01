import { z } from "zod";
import { writeFile } from "./native-classic-capture-test-fixture";
import {
  type Fixture,
  observation,
} from "./native-cli-managed-build-reader-fixture-update-capacity-evidence-report";
import { read } from "./native-cli-managed-process";
export function capacityData(
  fixture: Fixture,
  phase: "capacityBefore" | "capacityAfter",
  change: (report: Record<string, unknown>) => void,
) {
  const pin = fixture.observation[phase];
  const report = z.record(z.string(), z.unknown()).parse(read(pin));
  change(report);
  fixture.observation[phase] = writeFile(pin.path, JSON.stringify(report));
  observation(fixture);
}
