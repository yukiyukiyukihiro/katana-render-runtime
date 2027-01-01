import { describe } from "bun:test";
import { registerDiscoversAspectFixturesAlongside } from "./fidelity-suite-cases-discovers-aspect-fixtures-alongside";
import { registerHtmlMutationDuringKrr } from "./fidelity-suite-cases-html-mutation-during-krr";

describe("HTML fidelity suite options", () => {
  registerHtmlMutationDuringKrr();
});
registerDiscoversAspectFixturesAlongside();
