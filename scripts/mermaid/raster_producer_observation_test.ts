import { registerBrowserMismatchProjectionExposes } from "./raster-producer-observation-cases-browser-mismatch-projection-exposes";
import { registerCandidateSessionConfigReuses } from "./raster-producer-observation-cases-candidate-session-config-reuses";
import { registerConfigCliUnsupportedDuplicate } from "./raster-producer-observation-cases-config-cli-unsupported-duplicate";
import { registerInitialOfficialSessionCli } from "./raster-producer-observation-cases-initial-official-session-cli";
import { registerOfficialSessionConfigShares } from "./raster-producer-observation-cases-official-session-config-shares";

registerBrowserMismatchProjectionExposes();
registerCandidateSessionConfigReuses();
registerOfficialSessionConfigShares();
registerInitialOfficialSessionCli();
registerConfigCliUnsupportedDuplicate();
