import { expect, test } from "bun:test";
import { chromeFontTextNodeIds } from "./visual-state-fidelity";
export function registerVisitsDeepTextPseudo(): void {
  test("visits deep text, pseudo content, shadow trees and frame documents once", () => {
    const text = { nodeId: 7, nodeType: 3 };
    const root = {
      nodeId: 1,
      nodeType: 9,
      children: [
        {
          nodeId: 2,
          nodeType: 1,
          children: [
            { nodeId: 3, nodeType: 1, children: [{ nodeId: 4, nodeType: 1, children: [text] }] },
          ],
          shadowRoots: [{ nodeId: 5, nodeType: 11, children: [{ nodeId: 8, nodeType: 3 }] }],
          pseudoElements: [
            { nodeId: 6, nodeType: 1, children: [text, { nodeId: 9, nodeType: 3 }] },
          ],
          contentDocument: { nodeId: 10, nodeType: 9, children: [{ nodeId: 11, nodeType: 3 }] },
          templateContent: { nodeId: 12, nodeType: 11, children: [{ nodeId: 13, nodeType: 3 }] },
        },
      ],
    };
    expect(chromeFontTextNodeIds(root)).toEqual([7, 8, 9, 11, 13]);
    expect(() => chromeFontTextNodeIds({ nodeId: 0, nodeType: 3 })).toThrow(/live DOM identity/);
  });
}
