import { describe } from "bun:test";
import { registerCollectsEveryScrollFailure } from "./stage-score-cases-collects-every-scroll-failure";
import { registerLoaderCanonicalManifestWhose } from "./stage-score-cases-loader-canonical-manifest-whose";
import { registerStrictBinderRecomputesPixels } from "./stage-score-cases-strict-binder-recomputes-pixels";
import { registerStrictChromeReceiptValidates } from "./stage-score-cases-strict-chrome-receipt-validates";

describe("stage score contract", () => {
  registerLoaderCanonicalManifestWhose();
  registerCollectsEveryScrollFailure();
  registerStrictBinderRecomputesPixels();
  registerStrictChromeReceiptValidates();
});
