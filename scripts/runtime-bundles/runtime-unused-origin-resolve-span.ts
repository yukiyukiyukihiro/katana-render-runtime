import type {
  Frame,
  RawUnusedSource,
  UnusedDiagnostic,
  UnusedRawOrigin,
} from "./runtime-unused-origin-diagnostic-schema";
import type { Lines, Link } from "./runtime-unused-source-map";
export function retainedAssemblyPoint(
  ctxRaw: ReadonlyMap<string, RawUnusedSource>,
  ctxAssembled: string,
  at: number,
  link: Link | null,
  frame: Frame | undefined,
): (Link & { occurrence: number }) | null {
  if (!frame || !link || at < frame.start || frame.input.sourcePath !== link.source) return null;
  if (
    frame.input.transformRemovals.some(
      (range) => link.offset >= range.start && link.offset < range.end,
    )
  )
    return null;
  let expectedRaw = at - frame.start;
  for (const removed of frame.input.transformRemovals)
    if (expectedRaw >= removed.start) expectedRaw += removed.end - removed.start;
  if (link.offset !== expectedRaw) return null;
  if (ctxRaw.get(link.source)?.code[link.offset] !== ctxAssembled[at]) return null;
  return { ...link, occurrence: frame.input.occurrence };
}
export function resolveUnusedSpan(
  lines: Lines,
  diagnostic: UnusedDiagnostic,
  point: (offset: number) => Link & { occurrence: number },
  raw: ReadonlyMap<string, RawUnusedSource>,
): UnusedRawOrigin {
  const start = lines.biome(diagnostic.location.start.line, diagnostic.location.start.column);
  const end = lines.biome(diagnostic.location.end.line, diagnostic.location.end.column);
  if (end <= start) throw new Error("invalid diagnostic span");
  const first = point(start);
  for (let offset = start; offset < end; offset++) {
    const current = point(offset);
    if (
      current.source !== first.source ||
      current.occurrence !== first.occurrence ||
      current.offset !== first.offset + offset - start
    )
      throw new Error("discontinuous/ambiguous diagnostic span");
  }
  const source = raw.get(first.source);
  if (!source) throw new Error("missing raw source");
  return {
    sourcePath: first.source,
    sourceSha256: source.sha256,
    occurrence: first.occurrence,
    start: first.offset,
    end: first.offset + end - start,
  };
}
