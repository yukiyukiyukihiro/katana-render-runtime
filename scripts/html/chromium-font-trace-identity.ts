import fs from "node:fs";
import type { z } from "zod";
import {
  actualFontSchema,
  type EventArgs,
  type FontAxis,
  type FontCoordinate,
  isProcessRole,
  type ProcessRole,
  parseJsonValue,
  stringArg,
  TRACE_CATEGORY,
  traceEventSchema,
  traceSchema,
  variationPositionSchema,
} from "./chromium-font-trace-instance";
import {
  type FontIdentity,
  identityKey,
  type ParsedFontIdentity,
  parseDescriptor,
  parseTransform,
  type ScalerRejectionToken,
  validateStatic,
} from "./chromium-font-trace-observer-scaler-rejection-codes";
import {
  canonicalPhysicalFilePath,
  descriptorPathRejection,
  hasMissingDescriptorPath,
  validateVariable,
} from "./chromium-font-trace-variable";

function parseFontIdentity(args: EventArgs): ParsedFontIdentity {
  const actualValue = parseJsonValue(stringArg(args, "actualFont"));
  const actualResult = actualFontSchema.safeParse(actualValue);
  const positionResult = variationPositionSchema.safeParse(
    parseJsonValue(stringArg(args, "skiaVariationPosition")),
  );
  const descriptor = parseDescriptor(args);
  if (!actualResult.success)
    return {
      rejection: hasMissingDescriptorPath(actualValue)
        ? "observer-scaler-missing-descriptor-path"
        : "observer-scaler-invalid-font-schema",
    };
  if (!positionResult.success) return { rejection: "observer-scaler-invalid-variation-schema" };
  if (descriptor === undefined) return { rejection: "observer-scaler-invalid-font-schema" };
  const actual = actualResult.data;
  const position = positionResult.data;
  const pathRejection = descriptorPathRejection(actual.descriptorURL, actual.physicalFileSHA256);
  if (pathRejection !== undefined) return { rejection: pathRejection };
  let axes: FontAxis[] = [];
  let coordinates: FontCoordinate[] = [];
  if (!validateStatic(actual, position)) {
    const variable = validateVariable(actual, actualValue, position);
    if (typeof variable === "string") return { rejection: variable };
    axes = variable.axes;
    coordinates = variable.coordinates;
  }
  const physicalFilePath = canonicalPhysicalFilePath(actual.descriptorURL);
  return {
    identity: {
      processId: args.processId as number,
      processRole: args.processRole as ProcessRole,
      physicalFileSHA256: actual.physicalFileSHA256,
      ...(physicalFilePath === undefined ? {} : { physicalFilePath }),
      physicalFaceTtcIndex: actual.physicalFaceTtcIndex,
      postScriptName: actual.postScriptName,
      fvarTablePresent: actual.physicalFaceFvarTablePresent === true,
      axes,
      coordinates,
    },
  };
}
function parseSessionEvent(
  event: unknown,
  sessionId: string,
): z.infer<typeof traceEventSchema> | undefined {
  if (typeof event !== "object" || event === null || Array.isArray(event)) return undefined;
  const raw = event as Record<string, unknown>;
  if (raw.cat !== TRACE_CATEGORY) return undefined;
  const args = raw.args;
  if (typeof args !== "object" || args === null || Array.isArray(args))
    throw new Error("font observer event has no args object");
  if ((args as Record<string, unknown>).observerSessionId !== sessionId) return undefined;
  const parsed = traceEventSchema.safeParse(event);
  if (!parsed.success) throw new Error("font observer event schema mismatch");
  if (
    !isProcessRole(parsed.data.args.processRole) ||
    parsed.data.args.processId !== parsed.data.pid
  )
    throw new Error("font observer event process binding mismatch");
  return parsed.data;
}
export function readEvents(
  tracePath: string,
  sessionId: string,
): z.infer<typeof traceEventSchema>[] {
  const trace = traceSchema.parse(JSON.parse(fs.readFileSync(tracePath, "utf8")));
  return trace.traceEvents.flatMap((event) => {
    const parsed = parseSessionEvent(event, sessionId);
    return parsed === undefined ? [] : [parsed];
  });
}
export type TraceState = {
  retained: Map<string, { begin: boolean; end: boolean }>;
  strikes: Map<string, Set<number>>;
  scalers: Map<string, { identity: FontIdentity }>;
  scalerEvents: Set<string>;
  scalerRejections: Map<string, Set<ScalerRejectionToken>>;
  conflictingDescriptors: Set<string>;
};
const descriptorKey = (args: EventArgs, descriptor: { sha: string; length: number }): string =>
  `${args.processId}:${args.processRole}:${descriptor.sha}:${descriptor.length}`;
export function recordRetained(state: TraceState, args: EventArgs, serial: number): void {
  const key = `${args.processId}:${args.processRole}:${serial}`;
  const value = state.retained.get(key) ?? { begin: false, end: false };
  if (args.paintPhase === "begin" && parseTransform(args)) value.begin = true;
  if (args.paintPhase === "end") value.end = true;
  state.retained.set(key, value);
}
export function recordStrike(state: TraceState, args: EventArgs, serial: number): void {
  const descriptor = parseDescriptor(args);
  if (descriptor === undefined) return;
  const key = descriptorKey(args, descriptor);
  const serials = state.strikes.get(key) ?? new Set<number>();
  serials.add(serial);
  state.strikes.set(key, serials);
}
export function recordScaler(state: TraceState, args: EventArgs): void {
  const descriptor = parseDescriptor(args);
  if (descriptor === undefined) return;
  const key = descriptorKey(args, descriptor);
  state.scalerEvents.add(key);
  const parsed = parseFontIdentity(args);
  if (parsed.identity === undefined) {
    const rejections = state.scalerRejections.get(key) ?? new Set<ScalerRejectionToken>();
    rejections.add(parsed.rejection);
    state.scalerRejections.set(key, rejections);
    return;
  }
  const identity = parsed.identity;
  if (state.conflictingDescriptors.has(key)) return;
  const previous = state.scalers.get(key);
  if (previous !== undefined && identityKey(previous.identity) !== identityKey(identity)) {
    state.conflictingDescriptors.add(key);
    state.scalers.delete(key);
  } else if (previous === undefined) state.scalers.set(key, { identity });
  else if (
    previous.identity.physicalFilePath !== identity.physicalFilePath ||
    previous.identity.postScriptName !== identity.postScriptName
  )
    delete previous.identity.physicalFilePath;
}
