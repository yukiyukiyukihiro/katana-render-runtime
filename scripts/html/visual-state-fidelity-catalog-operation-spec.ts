import { specForDynamicCase } from "./dynamic-state";
import type { CatalogCase } from "./feature-catalog";
import {
  STATE_EXPRESSION,
  type VisualStateSpec,
} from "./visual-state-fidelity-chrome-font-identity-request";
import { VISUAL_STATE_SPECS } from "./visual-state-fidelity-specs";
export function catalogOperationSpec(entry: CatalogCase, state: string): VisualStateSpec {
  if (entry.mode === "visual") return visualCatalogOperationSpec(entry, state);
  const dynamic = specForDynamicCase(entry.id);
  const operationKind: Partial<Record<string, string>> = {
    "dynamic-dom": "script-load-observe",
    events: "script-real-events",
    async: "script-await-timer-microtask",
    observers: "script-await-mutation-delivery",
    resources: "script-await-resource-font",
  };
  return {
    caseId: entry.id,
    state,
    operationKind: operationKind[entry.id] ?? "",
    expression: dynamic.expression,
  };
}
function visualCatalogOperationSpec(entry: CatalogCase, state: string): VisualStateSpec {
  const spec = VISUAL_STATE_SPECS.find(
    (candidate) => candidate.caseId === entry.id && candidate.state === state,
  );
  if (!spec) throw new Error(`Missing visual state definition: ${entry.id}/${state}`);
  if (entry.id === "input-state") return { ...spec, expression: STATE_EXPRESSION };
  if (entry.id === "navigation") return navigationCatalogOperationSpec(spec, state);
  return spec;
}
function navigationCatalogOperationSpec(spec: VisualStateSpec, state: string): VisualStateSpec {
  if (state === "all-toc-links") {
    return {
      ...spec,
      expression: `({links:[...document.querySelectorAll('.toc-item[href^="#"]')].map(a=>({hash:a.hash,text:a.textContent,target:document.querySelector(a.hash)?.textContent||""}))})`,
    };
  }
  const destination = state === "top" ? "a" : state === "middle" ? "b" : "c";
  return {
    ...spec,
    expression: `({hash:location.hash,target:document.querySelector(location.hash)?.textContent||"",destination:${JSON.stringify(destination)}})`,
  };
}
