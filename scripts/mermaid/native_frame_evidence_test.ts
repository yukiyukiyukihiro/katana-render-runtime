import { describe } from "bun:test";
import { registerBindsConfigValuesCacheable } from "./native-frame-evidence-cases-binds-config-values-cacheable";
import { registerSidecarsWhoseInputCurrent } from "./native-frame-evidence-cases-sidecars-whose-input-current";

describe("native frame evidence", () => {
  registerBindsConfigValuesCacheable();
  registerSidecarsWhoseInputCurrent();
});
