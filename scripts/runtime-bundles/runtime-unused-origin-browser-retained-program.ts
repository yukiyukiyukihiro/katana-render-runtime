import type { BrowserUnusedProgram } from "./runtime-unused-origin-browser-program";
import type { RawUnusedSource } from "./runtime-unused-origin-diagnostic-schema";
import { inspectSequenceVmPrograms } from "./runtime-unused-origin-inspect-sequence-vm-owner";
export function browserRetainedProgram(program: BrowserUnusedProgram, code: string) {
  let rawAt = program.start;
  const retained: string[] = [];
  const positions: number[] = [];
  for (const removed of [...program.removals, { start: program.end, end: program.end }]) {
    if (removed.start < rawAt || removed.end < removed.start || removed.end > program.end)
      throw new Error("unknown browser type erasure");
    retained.push(code.slice(rawAt, removed.start));
    for (let offset = rawAt; offset < removed.start; offset++) positions.push(offset);
    rawAt = removed.end;
  }
  return { body: retained.join(""), positions };
}
export function verifySequenceVmProvenance(
  programs: readonly BrowserUnusedProgram[],
  raw: ReadonlyMap<string, RawUnusedSource>,
) {
  if (JSON.stringify(programs) !== JSON.stringify(inspectSequenceVmPrograms(raw)))
    throw new Error("changed sequence VM provenance");
}
