import assert from "node:assert/strict";
export const FenceLine = {
  isStart(line: string): boolean {
    return /^(`{3,}|~{3,})mermaid\b/.test(line.trim());
  },

  marker(line: string): string {
    const match = line.trim().match(/^(`{3,}|~{3,})/);
    assert(match, `Invalid Mermaid fence: ${line}`);
    const marker = match.at(1);
    assert(marker, `Invalid Mermaid fence marker: ${line}`);
    return marker;
  },
};
interface MermaidBlock {
  source: string;
  endIndex: number;
}
export const MermaidFenceBlock = {
  read(lines: string[], startIndex: number): MermaidBlock {
    const marker = FenceLine.marker(MermaidFenceBlock.lineAt(lines, startIndex));
    const endOffset = lines.slice(startIndex + 1).findIndex((line) => line.trim() === marker);
    assert(endOffset >= 0, `Mermaid fence is not closed at line ${startIndex + 1}`);
    const endIndex = startIndex + 1 + endOffset;
    return {
      source: lines
        .slice(startIndex + 1, endIndex)
        .join("\n")
        .trim(),
      endIndex,
    };
  },

  lineAt(lines: string[], index: number): string {
    const line = lines.at(index);
    if (line === undefined) {
      throw new Error(`Mermaid fence line is missing: ${index}`);
    }
    return line;
  },
};
