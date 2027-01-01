import { expect, test } from "bun:test";
import { spawnSync } from "node:child_process";
import { artifact, parserFixture } from "./parser-body-onload-generation-fixture-options";
export function registerCapturedUncurriedMethodsSurvive(): void {
  test("evaluation returns callable installer and passes receiver/event through registry", () => {
    const fixture = parserFixture();
    const source = "return [this.__krrNodeId, event];";
    expect(fixture.install(source, false)).toBeUndefined();
    expect(fixture.attributes.get("17")).toBe(source);
    expect(fixture.loadOverrides.has("load")).toBe(false);
    expect(fixture.handler()?.("event-value")).toEqual(["17", "event-value"]);
    expect(fixture.elementCalls).toEqual(["17"]);
    expect(fixture.calls).toEqual([
      { operation: "querySelector", args: ["body"] },
      { operation: "querySelector", args: ["body"] },
      { operation: "getAttribute", args: ["17", "onload"] },
      { operation: "setAttribute", args: ["17", "onload", source] },
    ]);
  });
  test("body/frameset precedence and no-node path preserve string IDs", () => {
    for (const [body, frameset, id] of [
      ["17", "29", "17"],
      [null, "29", "29"],
      [null, null, null],
    ]) {
      if (
        (typeof body !== "string" && body !== null) ||
        (typeof frameset !== "string" && frameset !== null) ||
        (typeof id !== "string" && id !== null)
      )
        throw new Error("Invalid unit row");
      const fixture = parserFixture({ body, frameset });
      fixture.install("return this.__krrNodeId;", false);
      if (id === null) {
        expect(fixture.handler()).toBeUndefined();
        expect(fixture.calls.every((call) => call.operation === "querySelector")).toBe(true);
      } else {
        expect(fixture.handler()?.(undefined)).toBe(id);
        expect(fixture.attributes.has(id)).toBe(true);
      }
    }
  });
  test("undefined source uses current attribute and null source clears handlers", () => {
    const fixture = parserFixture({ source: "return event;" });
    fixture.install(undefined, false);
    const event = {};
    expect(fixture.handler()?.(event)).toBe(event);
    fixture.attributes.delete("17");
    fixture.install(undefined, false);
    expect(fixture.handler()).toBeUndefined();
  });
  test("later unequal/equal attribute preserves handler and initial equal installs", () => {
    const fixture = parserFixture({ source: "return 1;" });
    fixture.install("return 1;", true);
    expect(fixture.handler()).toBeUndefined();
    fixture.install("return 2;", false);
    expect(fixture.handler()).toBeUndefined();
    fixture.install("return 1;", false);
    expect(fixture.handler()?.(undefined)).toBe(1);
    const handler = fixture.handler();
    fixture.install("return 2;", true);
    expect(fixture.handler()).toBe(handler);
    expect(fixture.calls.some((call) => call.operation === "setAttribute")).toBe(false);
  });
  test("invalid author code clears registry and captured overrides", () => {
    const fixture = parserFixture();
    fixture.install("invalid {", false);
    expect(fixture.handler()).toBeUndefined();
    expect(fixture.loadOverrides.has("load")).toBe(false);
  });
  test("native undefined failures remain distinct from successful setAttribute undefined", () => {
    for (const options of [{ queryError: true }, { attributeError: true }]) {
      const fixture = parserFixture(options);
      expect(fixture.install(undefined, false)).toBeUndefined();
      expect(fixture.handler()).toBeUndefined();
      expect(fixture.calls.some((call) => call.operation === "setAttribute")).toBe(false);
      if (options.queryError) {
        expect(fixture.elementCalls).toEqual([undefined, undefined]);
        expect(fixture.calls.find((call) => call.operation === "getAttribute")?.args).toEqual([
          undefined,
          "onload",
        ]);
      }
    }
  });
  test("captured uncurried methods survive page prototype redefinition", () => {
    // 改変された VM 内 Map の検査にも、外側の組み込み method を使う。
    const script = `
      const vm = require("node:vm");
      const fs = require("node:fs");
      const handlers = new WeakMap();
      const overrides = new WeakMap();
      const target = {};
      let attribute = null;
      const context = vm.createContext({
        window: target,
        __krrElements: new Map(),
        __krrEventHandlers: handlers,
        __krrLifecyclePropertyOverrides: overrides,
        __krrElement: id => ({ __krrNodeId: id }),
        __krrNativeDom: (op, id, name, value) => {
          if (op === "querySelector") return "17";
          if (op === "getAttribute") return attribute;
          if (op === "setAttribute") { attribute = value; return undefined; }
          throw Error("Unexpected unit op");
        },
      });
      const removed = new Set(["load"]);
      overrides.set(vm.runInContext("globalThis", context), removed);
      const installer = vm.runInContext(fs.readFileSync(0, "utf8"), context);
      if (typeof installer !== "function") throw Error("Missing installer");
      vm.runInContext('for (const [p, names] of [[WeakMap.prototype, ["get", "set"]], [Map.prototype, ["get", "set", "delete"]], [Set.prototype, ["delete"]]]) for (const n of names) p[n] = () => { throw Error("page override"); };', context);
      installer("return event;", false);
      if (Map.prototype.get.call(handlers.get(target), "load")("kept") !== "kept" || removed.has("load")) throw Error("Capture failed");
      attribute = null;
      installer(undefined, false);
      if (Map.prototype.has.call(handlers.get(target), "load")) throw Error("Captured delete failed");
      process.stdout.write("captured intrinsics preserved");
    `;
    const result = spawnSync("node", ["-e", script], {
      input: artifact.generated,
      encoding: "utf8",
    });
    if (result.error) throw result.error;
    expect(result.status).toBe(0);
    expect(result.stderr).toBe("");
    expect(result.stdout).toBe("captured intrinsics preserved");
  });
}
