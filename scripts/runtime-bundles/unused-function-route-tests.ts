import { expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { z } from "zod";
import {
  inspectNodeFunctionPrograms,
  nodeFunctionUnusedContext,
  verifyUnusedSources,
} from "./runtime-unused-contexts";
import { BrowserUnusedOrigin, physicalUnusedSource } from "./runtime-unused-origin";
import { assembleNodeFunctionResource } from "./runtime-unused-origin-inspect-node-programs";
import {
  functionOrigin,
  functionRaw,
  functionResource,
  functionRoot,
  functionRoute,
  replaceNodeFunctionSource,
} from "./unused-function-fixture";
import { diagnosticAt } from "./unused-source-fixture";

export function unusedFunctionRouteTests(): void {
  const nodeFunctionDrifts = [
    ["missing", "producer", "const installStaticLoadHandler = (", "const missing = ("],
    [
      "rebind",
      "producer",
      'const install = new Function(\n    "globalThis",\n    "window",',
      'const Function = () => {}; const install = new Function(\n    "globalThis",\n    "window",',
    ],
    [
      "body template",
      "producer",
      "const bodyLoadHandler = source.match(",
      "const changedBodyLoadHandler = source.match(",
    ],
    ["caller", "producer", "  install();", "  otherInstall();"],
    [
      "selected resource suffix",
      "resource",
      'const handler = Function("event", String(source));',
      'const handler = Function("event", String(source + ""));',
    ],
    [
      "body-load-handler selected span",
      "resource",
      'if (source === null || source === undefined) {\n    __krrStoreEventHandler(window, "load", null);',
      "if (source === null)",
    ],
    [
      "static-body-load-handler selected span",
      "resource",
      "if (laterToken) {\n    const nodeId =",
      "if (!laterToken) {\n    const nodeId =",
    ],
  ] as const;

  test.each(nodeFunctionDrifts)(
    "node Function refuses actual %s drift",
    (_kind, target, before, after) => {
      const producer = functionRaw.get(functionRoute[0] ?? "");
      if (!producer) throw new Error("missing Function fixture");
      const changedProducer =
        target === "producer"
          ? physicalUnusedSource(
              Buffer.from(replaceNodeFunctionSource(producer.code, before, after)),
            )
          : producer;
      const resourceName =
        _kind === "static-body-load-handler selected span"
          ? functionRoute.find((name) => name.endsWith("11-document.js"))
          : functionRoute.find((name) => name.endsWith("05-element-identity.js"));
      const changedRaw = new Map(functionRaw);
      if (target === "resource" && resourceName) {
        const resource = changedRaw.get(resourceName);
        if (!resource) throw new Error("missing Function resource fixture");
        changedRaw.set(
          resourceName,
          physicalUnusedSource(
            Buffer.from(replaceNodeFunctionSource(resource.code, before, after)),
          ),
        );
      }
      const changedResource =
        target === "resource" ? assembleNodeFunctionResource(changedRaw) : functionResource;
      expect(() => inspectNodeFunctionPrograms(changedProducer, changedResource)).toThrow(
        /node Function/,
      );
    },
  );
  test.each(functionRoute)("node Function refuses missing/drifting physical %s", (name) => {
    const file = path.join(functionRoot, name);
    const before = fs.readFileSync(file);
    try {
      fs.writeFileSync(file, `${before.toString()}\n// changed`);
      expect(() => verifyUnusedSources(functionRoot, functionRaw)).toThrow();
      expect(() => nodeFunctionUnusedContext(functionRoot, functionRaw)).toThrow();
    } finally {
      fs.writeFileSync(file, before);
    }
  });

  test.each(["generated", "source-hash", "body-code", "map-content", "map-gap", "realm"])(
    "node Function mapping fails closed on %s",
    (kind) => {
      let code = functionOrigin.assembled;
      let map = functionOrigin.map;
      const raw = new Map(functionRaw);
      if (kind === "body-code")
        code = code.replace("__krrInstallBodyLoadHandler", "__krrChangedBodyLoadHandler");
      if (kind === "source-hash") {
        const name = functionRoute[6] ?? "";
        const source = raw.get(name);
        if (!source) throw new Error("missing Function resource");
        raw.set(name, { ...source, sha256: "0".repeat(64) });
      }
      if (kind === "map-content" || kind === "map-gap") {
        const value = z
          .object({ sourcesContent: z.array(z.string()), mappings: z.string() })
          .passthrough()
          .parse(JSON.parse(map));
        if (kind === "map-content") value.sourcesContent[0] = "changed raw source";
        else value.mappings = "";
        map = JSON.stringify(value);
      }
      expect(() => {
        const origin = new BrowserUnusedOrigin(
          code,
          map,
          functionOrigin.programs,
          raw,
          kind === "realm" ? "browser" : "node-function",
        );
        return origin.resolve(
          diagnosticAt(
            code,
            kind === "generated" ? 0 : code.indexOf("__krrInstallBodyLoadHandler"),
            kind === "generated" ? 1 : 26,
          ),
          "assembled",
        );
      }).toThrow();
    },
  );
}
