import { registerBuildReceiptOverCapacity } from "./native-render-provenance-cases-build-receipt-over-capacity";
import { registerBuildReceiptReapedProxy } from "./native-render-provenance-cases-build-receipt-reaped-proxy";
import { registerBuildReceiptWriterShaped } from "./native-render-provenance-cases-build-receipt-writer-shaped";
import { registerInventoryLegacyReceipts } from "./native-render-provenance-cases-inventory-legacy-receipts";
import { registerNormalZenOptionalString } from "./native-render-provenance-cases-normal-zen-optional-string";
import { registerReceiptHelpersEnforceCanonical } from "./native-render-provenance-cases-receipt-helpers-enforce-canonical";
import { registerRefCount3444 } from "./native-render-provenance-cases-ref-count-34-44";

registerReceiptHelpersEnforceCanonical();
registerBuildReceiptWriterShaped();
registerBuildReceiptReapedProxy();
registerBuildReceiptOverCapacity();
registerInventoryLegacyReceipts();
registerNormalZenOptionalString();
registerRefCount3444();
