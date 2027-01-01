import { describe } from "bun:test";
import { registerAmbientLocalCannotSuppress } from "./duplication-check-cases-ambient-local-cannot-suppress";
import { registerArchivesCompressedProbeFinal } from "./duplication-check-cases-archives-compressed-probe-final";
import { registerExcludesPhysicallyEmptySources } from "./duplication-check-cases-excludes-physically-empty-sources";
import { registerGateCliArgumentsKeeps } from "./duplication-check-cases-gate-cli-arguments-keeps";
import { registerKeepsShortOwnedSources } from "./duplication-check-cases-keeps-short-owned-sources";
import { registerRootValueTypeTypeof } from "./duplication-check-cases-root-value-type-typeof";
import { registerSourceChangesPathsEscaping } from "./duplication-check-cases-source-changes-paths-escaping";
import { registerUnknownManifestFieldsEscaping } from "./duplication-check-cases-unknown-manifest-fields-escaping";
import { registerValidatesActualInventoryProbe } from "./duplication-check-cases-validates-actual-inventory-probe";

describe("duplication report validation", () => {
  registerRootValueTypeTypeof();
  registerExcludesPhysicallyEmptySources();
  registerSourceChangesPathsEscaping();
});
describe("jscpd configuration isolation", () => {
  registerAmbientLocalCannotSuppress();
});
describe("jscpd report preservation", () => {
  registerArchivesCompressedProbeFinal();
  registerKeepsShortOwnedSources();
  registerValidatesActualInventoryProbe();
});
describe("Draw.io asset ownership boundary", () => {
  registerUnknownManifestFieldsEscaping();
});
registerGateCliArgumentsKeeps();
