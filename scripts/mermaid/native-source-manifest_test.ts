import { registerCoverageDigestIgnoresQuality } from "./native-source-manifest-cases-coverage-digest-ignores-quality";
import { registerNoncanonicalRootsMalformedLive } from "./native-source-manifest-cases-noncanonical-roots-malformed-live";
import { registerSortDigestConvention } from "./native-source-manifest-cases-sort-digest-convention";

registerSortDigestConvention();
registerCoverageDigestIgnoresQuality();
registerNoncanonicalRootsMalformedLive();
