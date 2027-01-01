import { z } from "zod";
import type {
  RuntimeDefinitionProvenance,
  RuntimeFragmentInput,
} from "./runtime-source-provenance";
export const unusedDiagnosticSchema = z.object({
  severity: z.enum(["warning", "error", "information"]),
  category: z.string(),
  message: z.string(),
  location: z.object({
    path: z.string(),
    start: z.object({ line: z.number().int().positive(), column: z.number().int().positive() }),
    end: z.object({ line: z.number().int().positive(), column: z.number().int().positive() }),
  }),
});
export type UnusedDiagnostic = z.infer<typeof unusedDiagnosticSchema>;
export type RawUnusedSource = Readonly<{ code: string; sha256: string }>;
export type NodeFunctionSegment = {
  sourcePath: string;
  sourceSha256: string;
  sourceStart: number;
  assembledStart: number;
  assembledEnd: number;
};
export type NodeFunctionResource = RawUnusedSource & {
  segments: readonly NodeFunctionSegment[];
};

export function mapResourceRange(resource: NodeFunctionResource, start: number, end: number) {
  const segment = resource.segments.find(
    (candidate) => start >= candidate.assembledStart && end <= candidate.assembledEnd,
  );
  if (!segment) throw new Error("node Function span crosses bootstrap source boundary");
  return {
    sourcePath: segment.sourcePath,
    sourceSha256: segment.sourceSha256,
    start: segment.sourceStart + start - segment.assembledStart,
    end: segment.sourceStart + end - segment.assembledStart,
  };
}

export type UnusedStage = "normalized" | "assembled";
export interface UnusedRawOrigin {
  sourcePath: string;
  sourceSha256: string;
  occurrence: number;
  start: number;
  end: number;
}
export interface NormalizedFrame {
  start: number;
  end: number;
  assembledStart: number;
}
export interface Frame {
  input: RuntimeFragmentInput;
  start: number;
  end: number;
}
function transformedSource(input: RuntimeFragmentInput, raw: string): string {
  let end = 0;
  const parts: string[] = [];
  for (const removed of input.transformRemovals) {
    if (removed.start < end || removed.end < removed.start || removed.end > raw.length)
      throw new Error("invalid transform removal");
    parts.push(raw.slice(end, removed.start));
    end = removed.end;
  }
  parts.push(raw.slice(end));
  return parts.join("");
}
export function inputFrames(
  ctxProvenance: RuntimeDefinitionProvenance,
  ctxRaw: ReadonlyMap<string, RawUnusedSource>,
  ctxAssembled: string,
): Frame[] {
  const labels = ctxProvenance.generatedSpans.filter((span) => span.kind === "label");
  if (labels.length !== ctxProvenance.rawInputs.length) throw new Error("missing input frame");
  let previousEnd = 0;
  return ctxProvenance.rawInputs.map((input, index) => {
    const label = labels[index];
    const raw = ctxRaw.get(input.sourcePath);
    if (
      !label ||
      !raw ||
      input.occurrence !== index ||
      raw.sha256 !== input.sourceSha256 ||
      raw.code.length !== input.rawLength
    )
      throw new Error("missing/changed physical source");
    const prefix = `/* ${input.label} */\n`;
    if (ctxAssembled.slice(label.start, label.end) !== prefix)
      throw new Error("changed input label");
    const content = transformedSource(input, raw.code);
    const end = label.end + content.length;
    if (label.start < previousEnd || label.end < label.start)
      throw new Error("ambiguous input frames");
    previousEnd = end;
    if (ctxAssembled.slice(label.end, end) !== content) throw new Error("changed assembled input");
    return { input, start: label.end, end };
  });
}
export function normalizedInputFrames(
  ctxProvenance: RuntimeDefinitionProvenance,
  ctxAssembled: string,
): NormalizedFrame[] {
  const frames: NormalizedFrame[] = [];
  const parts: string[] = [];
  let assembled = 0;
  let normalized = 0;
  for (const removed of [...ctxProvenance.duplicateRemovals].sort((a, b) => a.start - b.start)) {
    if (
      !Number.isInteger(removed.start) ||
      !Number.isInteger(removed.end) ||
      removed.start < assembled ||
      removed.end < removed.start ||
      removed.end > ctxAssembled.length
    )
      throw new Error("invalid normalization removal");
    const retained = ctxAssembled.slice(assembled, removed.start);
    frames.push({
      start: normalized,
      end: normalized + retained.length,
      assembledStart: assembled,
    });
    parts.push(retained, "\n");
    normalized += retained.length + 1;
    assembled = removed.end;
  }
  const retained = ctxAssembled.slice(assembled);
  frames.push({
    start: normalized,
    end: normalized + retained.length,
    assembledStart: assembled,
  });
  parts.push(retained);
  if (parts.join("") !== ctxProvenance.code) throw new Error("changed normalization code/ranges");
  return frames;
}
