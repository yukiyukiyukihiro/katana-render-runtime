import fs from "node:fs";
import path from "node:path";
import { createContext, runInContext } from "node:vm";
import { parserBodyOnloadDirectory } from "./parser-body-onload-generation";
export const root = path.resolve(import.meta.dir, "../..");
export const directory = path.join(root, parserBodyOnloadDirectory);
export const original = fs.readFileSync(path.join(directory, "parser_body_onload.js"), "utf8");
export const artifact = { generated: "" };
interface ParserFixtureOptions {
  body?: string | null;
  frameset?: string | null;
  source?: string | null;
  queryError?: boolean;
  attributeError?: boolean;
}
export function parserFixture(options: ParserFixtureOptions = {}) {
  const target = {};
  const elements = new Map<string, { readonly __krrNodeId: string }>();
  const handlers = new WeakMap<object, Map<string, (event: unknown) => unknown>>();
  const overrides = new WeakMap<object, Set<string>>();
  const attributes = new Map<string, string>();
  const calls: { operation: string; args: unknown[] }[] = [];
  const elementCalls: (string | null | undefined)[] = [];
  const bodyId = options.body === undefined ? "17" : options.body;
  const framesetId = options.frameset ?? null;
  for (const id of [bodyId, framesetId]) {
    if (id !== null && options.source !== null && options.source !== undefined) {
      attributes.set(id, options.source);
    }
  }
  const querySelector = (selector: unknown): string | null | undefined => {
    if (options.queryError) return undefined;
    if (selector === "body") return bodyId;
    if (selector === "html > frameset") return framesetId;
    throw new Error("Unexpected unit selector");
  };
  const getAttribute = (id: unknown, name: unknown): string | null | undefined => {
    if (options.attributeError || id === undefined) return undefined;
    if (typeof id !== "string" || name !== "onload") throw new Error("Invalid unit attribute");
    return attributes.get(id) ?? null;
  };
  const setAttribute = (id: unknown, name: unknown, value: unknown): undefined => {
    if (typeof id !== "string" || name !== "onload" || typeof value !== "string") {
      throw new Error("Invalid unit mutation");
    }
    attributes.set(id, value);
    return undefined;
  };
  const nativeDom = (operation: string, ...args: unknown[]): string | null | undefined => {
    calls.push({ operation, args });
    switch (operation) {
      case "querySelector":
        return querySelector(args[0]);
      case "getAttribute":
        return getAttribute(args[0], args[1]);
      case "setAttribute":
        return setAttribute(args[0], args[1], args[2]);
      default:
        throw new Error("Unexpected unit nativeDom operation");
    }
  };
  const element = (id: string | null | undefined) => {
    elementCalls.push(id);
    if (id === null || id === undefined) return null;
    const value = { __krrNodeId: id };
    elements.set(id, value);
    return value;
  };
  const context = createContext({
    window: target,
    __krrNativeDom: nativeDom,
    __krrElement: element,
    __krrElements: elements,
    __krrEventHandlers: handlers,
    __krrLifecyclePropertyOverrides: overrides,
  });
  const pageGlobal: unknown = runInContext("globalThis", context);
  if (typeof pageGlobal !== "object" || pageGlobal === null) throw new Error("Missing VM global");
  const loadOverrides = new Set(["load"]);
  overrides.set(pageGlobal, loadOverrides);
  const installer: unknown = runInContext(artifact.generated, context);
  if (typeof installer !== "function") throw new Error("Parser result must be a Function");
  return {
    install: (source: string | undefined, later: boolean): unknown =>
      Reflect.apply(installer, undefined, [source, later]),
    handler: () => handlers.get(target)?.get("load"),
    calls,
    elementCalls,
    elements,
    attributes,
    loadOverrides,
    context,
  };
}
