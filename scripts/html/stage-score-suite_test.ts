import { registerFontInventoryInventorySha256 } from "./stage-score-suite-cases-font-inventory-inventory-sha256";
import { registerMissingDuplicateUnrecognizedMismatched } from "./stage-score-suite-cases-missing-duplicate-unrecognized-mismatched";
import { registerMissingLoadingMismatchChrome } from "./stage-score-suite-cases-missing-loading-mismatch-chrome";
import { registerPhysicalCatalogCaptureV2 } from "./stage-score-suite-cases-physical-catalog-capture-v2";
import { registerStrictMissingUnknownSwapped } from "./stage-score-suite-cases-strict-missing-unknown-swapped";

registerPhysicalCatalogCaptureV2();
registerMissingLoadingMismatchChrome();
registerFontInventoryInventorySha256();
registerStrictMissingUnknownSwapped();
registerMissingDuplicateUnrecognizedMismatched();
