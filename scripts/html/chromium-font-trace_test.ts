import { registerAcceptedPhysicalAliasesRetain } from "./chromium-font-trace-cases-accepted-physical-aliases-retain";
import { registerJoinStrict } from "./chromium-font-trace-cases-join-strict";
import { registerUsedScalerRejectionsGranular } from "./chromium-font-trace-cases-used-scaler-rejections-granular";

registerJoinStrict();
registerUsedScalerRejectionsGranular();
registerAcceptedPhysicalAliasesRetain();
