import { registerAggregationMissingDuplicate } from "./managed-full-compare-cases-aggregation-missing-duplicate";
import { registerBuildBindsSourceRecords } from "./managed-full-compare-cases-build-binds-source-records";
import { registerInputPinsCanonical } from "./managed-full-compare-cases-input-pins-canonical";
import { registerNativeSemanticsBindActual } from "./managed-full-compare-cases-native-semantics-bind-actual";
import { registerProjectedRasterEvidencePreserves } from "./managed-full-compare-cases-projected-raster-evidence-preserves";
import { registerPythonRoutePinsResolved } from "./managed-full-compare-cases-python-route-pins-resolved";

registerBuildBindsSourceRecords();
registerInputPinsCanonical();
registerAggregationMissingDuplicate();
registerNativeSemanticsBindActual();
registerProjectedRasterEvidencePreserves();
registerPythonRoutePinsResolved();
