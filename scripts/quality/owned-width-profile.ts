import {
  NATIVE_WIDTH_CONSUMER_PINS,
  PUBLISHED_WIDTH_CONSUMER_PINS,
} from "../runtime-bundles/native-width-consumer-contract";
import {
  isPublishedMermaidInput,
  publishedMermaidInputs,
} from "../runtime-bundles/published-mermaid";
import { add, type ContractContext, type TypeScope } from "./owned-context";
import {
  NATIVE_WIDTH_BBOX_TRACE,
  NATIVE_WIDTH_HOST,
  NATIVE_WIDTH_TEST_CONSUMERS,
  NATIVE_WIDTH_TRACE,
  NATIVE_WIDTH_TYPE_PROFILE,
} from "./owned-input-paths";
import type { OwnedValidationReport } from "./owned-report";
import { sha } from "./owned-source-safety";
import { isolatedStrictJsProfile } from "./owned-type-scopes";

function nativeWidthTypeProfile(scope: TypeScope | undefined): boolean {
  return isolatedStrictJsProfile(
    scope,
    new Set([NATIVE_WIDTH_TRACE, NATIVE_WIDTH_BBOX_TRACE, NATIVE_WIDTH_HOST]),
  );
}

export function nativeWidthTraceBinding(
  context: ContractContext,
  types: TypeScope[],
): OwnedValidationReport["nativeWidthTrace"] {
  const present = context.visible.has(NATIVE_WIDTH_TRACE);
  const selected = types.find((scope) => scope.name === NATIVE_WIDTH_TYPE_PROFILE);
  const active =
    present || NATIVE_WIDTH_TEST_CONSUMERS.some((name) => context.visible.has(name)) || !!selected;
  let published: ReturnType<typeof publishedMermaidInputs> | undefined;
  const consumerSources = active
    ? NATIVE_WIDTH_TEST_CONSUMERS.map((name) => {
        if (isPublishedMermaidInput(context.root, name)) {
          published ??= publishedMermaidInputs();
          return { path: name, sha256: published(name).sha256 };
        }
        return { path: name, sha256: context.visible.has(name) ? sha(context.read(name)) : null };
      })
    : [];
  const consumerVerified = active && verifyNativeWidthConsumers(context, consumerSources);
  const typeProfileVerified = nativeWidthTypeProfile(selected);
  if (active) {
    if (!present) add(context, "native-test-trace-missing", NATIVE_WIDTH_TRACE);
    if (!consumerVerified)
      add(context, "native-test-trace-consumer-unverified", NATIVE_WIDTH_TRACE);
    if (!typeProfileVerified)
      add(
        context,
        "native-test-trace-type-profile-unverified",
        NATIVE_WIDTH_TRACE,
        NATIVE_WIDTH_TYPE_PROFILE,
      );
  }
  return {
    path: NATIVE_WIDTH_TRACE,
    present,
    consumerSources,
    consumerVerified,
    typeProfile: NATIVE_WIDTH_TYPE_PROFILE,
    typeProfileVerified,
    hostDeclaration: NATIVE_WIDTH_HOST,
  };
}

export function verifyNativeWidthConsumers(
  context: Pick<ContractContext, "root" | "tracked">,
  sources: ReadonlyArray<{ path: string; sha256: string | null }>,
): boolean {
  return NATIVE_WIDTH_TEST_CONSUMERS.every((name) => {
    const published = isPublishedMermaidInput(context.root, name);
    if (!published && !context.tracked.has(name)) return false;
    const expected = published
      ? PUBLISHED_WIDTH_CONSUMER_PINS[name]
      : NATIVE_WIDTH_CONSUMER_PINS[name];
    return !!expected && sources.some((row) => row.path === name && row.sha256 === expected);
  });
}
