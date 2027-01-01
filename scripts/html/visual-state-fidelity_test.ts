import { describe } from "bun:test";
import { registerCatalogStage90RejectionDiagnostics } from "./visual-state-fidelity-cases-catalog-stage90-rejection-diagnostics";
import { registerChromeFontIdentityRequest } from "./visual-state-fidelity-cases-chrome-font-identity-request";
import { registerCopiesPriorUnknownReceipt } from "./visual-state-fidelity-cases-copies-prior-unknown-receipt";
import { registerCoversEveryCatalogBoundary } from "./visual-state-fidelity-cases-covers-every-catalog-boundary";
import { registerKeepsFinal99HistoricalInterim90 } from "./visual-state-fidelity-cases-keeps-final99-historical-interim90";
import { registerRetainedChromeSystemFont } from "./visual-state-fidelity-cases-retained-chrome-system-font";
import { registerSerializesPlannedTargetSelectors } from "./visual-state-fidelity-cases-serializes-planned-target-selectors";
import { registerVisitsDeepTextPseudo } from "./visual-state-fidelity-cases-visits-deep-text-pseudo";

describe("catalog stage90 resume receipts", () => {
  registerCopiesPriorUnknownReceipt();
});
describe("Chrome rendered text inventory", () => {
  registerVisitsDeepTextPseudo();
});
describe("input-state visual operation coverage", () => {
  registerCoversEveryCatalogBoundary();
});
registerChromeFontIdentityRequest();
registerRetainedChromeSystemFont();
registerCatalogStage90RejectionDiagnostics();
describe("catalog visual state inventory", () => {
  registerSerializesPlannedTargetSelectors();
});
describe("input-state visual fidelity phases", () => {
  registerKeepsFinal99HistoricalInterim90();
});
