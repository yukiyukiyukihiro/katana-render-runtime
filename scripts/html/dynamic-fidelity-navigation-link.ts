import fs from "node:fs";
import path from "node:path";
import { assertOnlyKeys } from "./dynamic-fidelity-capture-krr-state";
import {
  assertPointerTrace,
  nonNegativeNumber,
  positiveInteger,
  positiveNumber,
  requireJsonArray,
  requireJsonRecord,
  requireText,
} from "./dynamic-fidelity-stable-json";
import type { JsonValue } from "./dynamic-state";
import { sha256File } from "./reference-capture";
export function assertNavigationLink(
  value: JsonValue,
  destination: string | undefined,
  previousHash: string,
  sourceSha256: string | undefined,
): { destination: string; targetNodeId: number; pointerTrace: JsonValue[]; capturePath: string } {
  const link = requireJsonRecord(value, "navigation link evidence");
  assertOnlyKeys(
    link,
    [
      "destination",
      "hash",
      "scrollY",
      "capturePath",
      "captureSha256",
      "targetVisible",
      "svgPath",
      "svgSha256",
      "hashBefore",
      "hashAfter",
      "frame",
      "pointerTrace",
      "sourceSha256",
    ],
    "navigation link evidence",
  );
  if (
    destination === undefined ||
    sourceSha256 === undefined ||
    link.destination !== destination ||
    link.hash !== destination ||
    link.hashBefore !== previousHash ||
    link.hashAfter !== destination ||
    link.sourceSha256 !== sourceSha256 ||
    link.targetVisible !== true ||
    typeof link.scrollY !== "number" ||
    !nonNegativeNumber(link.scrollY)
  )
    throw new Error("All-TOC target, source, or hash sequence differs from the catalog");
  const frame = requireJsonRecord(link.frame, "navigation destination frame");
  assertOnlyKeys(frame, ["generation", "contentHeight", "scrollY"], "navigation frame");
  if (
    !positiveInteger(frame.generation) ||
    !positiveNumber(frame.contentHeight) ||
    !nonNegativeNumber(frame.scrollY) ||
    frame.scrollY !== link.scrollY
  )
    throw new Error("All-TOC destination frame is incomplete or inconsistent");
  const pointerTrace = requireJsonArray(link.pointerTrace, "navigation link pointer trace");
  if (pointerTrace.length !== 3) throw new Error("Each TOC link needs one actual pointer click");
  assertDetailedPointerTrace(pointerTrace);
  const finalPointer = requireJsonRecord(pointerTrace[2], "final navigation pointer step");
  const finalPointerFrame = requireJsonRecord(
    finalPointer.postFrame,
    "final navigation pointer frame",
  );
  if (
    finalPointerFrame.generation !== frame.generation ||
    finalPointerFrame.scrollY !== frame.scrollY
  )
    throw new Error("TOC screenshot frame differs from the actual final pointer frame");
  const pointerTarget = requireJsonRecord(pointerTrace[0], "navigation pointer target");
  const targetNodeId = positiveInteger(pointerTarget.targetNodeId)
    ? pointerTarget.targetNodeId
    : undefined;
  if (targetNodeId === undefined) throw new Error("TOC pointer target node is invalid");
  const capturePathValue = requireText(link.capturePath, "TOC capture path");
  if (!path.isAbsolute(capturePathValue)) throw new Error("TOC link capture path must be absolute");
  const capturePath = path.resolve(capturePathValue);
  if (
    !fs.existsSync(capturePath) ||
    fs.lstatSync(capturePath).isSymbolicLink() ||
    !fs.lstatSync(capturePath).isFile()
  )
    throw new Error("TOC link capture path is not a physical file");
  const captureSha256 = requireSha(link.captureSha256, "TOC capture SHA");
  if (sha256File(capturePath) !== captureSha256)
    throw new Error("TOC link capture file digest mismatch");
  return { destination, targetNodeId, pointerTrace, capturePath };
}
export function assertDetailedPointerTrace(steps: JsonValue[]): void {
  assertPointerTrace(steps);
  for (const value of steps) {
    const step = requireJsonRecord(value, "pointer dispatch step");
    assertOnlyKeys(
      step,
      ["kind", "targetNodeId", "x", "y", "preFrame", "postFrame"],
      "pointer dispatch step",
    );
    for (const frameName of ["preFrame", "postFrame"]) {
      const frame = requireJsonRecord(step[frameName], `${frameName} pointer frame`);
      assertOnlyKeys(
        frame,
        ["generation", "scrollY", "contentHeight"],
        `${frameName} pointer frame`,
      );
      if (
        !positiveInteger(frame.generation) ||
        !nonNegativeNumber(frame.scrollY) ||
        (frame.contentHeight !== undefined && !nonNegativeNumber(frame.contentHeight))
      )
        throw new Error("Pointer dispatch frame lacks actual generation or scroll");
    }
  }
}
export function requireSha(value: JsonValue | undefined, name: string): string {
  const sha = requireText(value, name);
  if (!/^[a-f0-9]{64}$/.test(sha)) throw new Error(`Invalid ${name}`);
  return sha;
}
