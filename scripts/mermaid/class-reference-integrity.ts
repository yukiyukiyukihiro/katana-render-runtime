import {
  assertSeparation,
  inspectEdges,
  inspectNodes,
} from "./class-reference-integrity-inspect-nodes";
import {
  type ClassReferenceIntegrity,
  type ClassReferenceLanguage,
  CONTRACTS,
} from "./class-reference-integrity-language";
import { readSvg } from "./class-reference-integrity-svg";

export type {
  ClassReferenceIntegrity,
  ClassReferenceLanguage,
} from "./class-reference-integrity-language";
export function inspectClassReference(
  svg: string,
  language: ClassReferenceLanguage,
): ClassReferenceIntegrity {
  const report: ClassReferenceIntegrity = {
    accepted: false,
    reasons: [],
    nodes: [],
    edges: 0,
    scope: "class-inheritance-text-anchors",
  };
  try {
    const { root, css } = readSvg(svg);
    const contract = CONTRACTS[language];
    inspectNodes(root, css, contract, report);
    assertSeparation(report.nodes);
    inspectEdges(root, css, contract, report);
    report.accepted = true;
  } catch (error) {
    report.reasons.push(error instanceof Error ? error.message : "unsupported:exception");
  }
  return report;
}
