import fs from "node:fs";
import path from "node:path";
import { parseSync } from "@swc/core";
import { readUnusedPhysicalSource } from "./runtime-unused-contexts";
import { browserAstNodes, nodeFunctionRoute } from "./runtime-unused-origin-browser-program";
import { unusedDiagnosticSchema } from "./runtime-unused-origin-diagnostic-schema";
import { assembleNodeFunctionResource } from "./runtime-unused-origin-inspect-node-programs";
import { verifyNodeFunctionRoute } from "./runtime-unused-origin-node-ast";
import { Lines } from "./runtime-unused-source-map";
import type { GateRow } from "./unused-declarations";
import { collectStandardUnusedRawBiome, gateRawReport } from "./unused-raw-report";
import { digest, type StandardUnusedRawRun } from "./unused-raw-schema";

// 公開物と同じプログラムでのみ、別断片からの実際の再代入を検査する。
const program = "crates/katana-render-runtime/src/renderer/backends/html_runtime/dom_bootstrap.js";
const assembledSha = "2027154175f59e7619495b1451876abce774d758d4e57aef0c6e2c1d93c2f82b";

export function createBootstrapLint(root: string, cwd: string, code: string) {
  const file = path.join(cwd, program);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, code, { flag: "wx" });
  for (const name of ["biome.json", "package.json"]) {
    fs.writeFileSync(path.join(cwd, name), readUnusedPhysicalSource(root, name).code, {
      flag: "wx",
    });
  }
  const modules = path.join(cwd, "node_modules");
  fs.symlinkSync(path.join(root, "node_modules"), modules, "junction");
  return {
    collect: () => collectStandardUnusedRawBiome(cwd, path.join(cwd, "tmp/gate")),
    inspect(selected: StandardUnusedRawRun) {
      const report = gateRawReport(cwd, selected);
      if (
        selected.exitCode !== 0 ||
        report.diagnostics.length ||
        !selected.snapshot.sources.some(
          (row) => row.sourcePath === program && row.sourceSha256 === digest(code),
        )
      )
        throw new Error("assembled bootstrap Biome check failed");
      return selected.snapshot;
    },
    close: () => fs.unlinkSync(modules),
  };
}

function verifyBootstrapLint(root: string, cwd: string, code: string) {
  const lint = createBootstrapLint(root, cwd, code);
  try {
    return lint.inspect(lint.collect());
  } finally {
    lint.close();
  }
}

function assignmentNames(code: string) {
  const tree = parseSync(code, { syntax: "ecmascript" });
  return new Set(
    browserAstNodes(tree).flatMap(({ node }) => {
      if (node.type !== "AssignmentExpression" || node.operator !== "=") return [];
      const left = node.left;
      return left &&
        typeof left === "object" &&
        "type" in left &&
        left.type === "Identifier" &&
        "value" in left &&
        typeof left.value === "string"
        ? [left.value]
        : [];
    }),
  );
}

function declarationName(code: string, start: number, end: number) {
  if (code.slice(start, end) !== "let") return;
  const bytes = Buffer.byteLength(code.slice(0, start));
  for (const item of parseSync(code, { syntax: "ecmascript" }).body) {
    if (
      item.type !== "VariableDeclaration" ||
      item.kind !== "let" ||
      item.span.start - 1 !== bytes ||
      item.declarations.length !== 1
    )
      continue;
    const binding = item.declarations[0];
    if (binding?.id.type === "Identifier" && binding.init) return binding.id.value;
  }
}

export function inspectBootstrapMutations(
  root: string,
  directory: string,
  run: StandardUnusedRawRun,
  rows: GateRow[],
) {
  const fragments = nodeFunctionRoute.slice(2);
  const matches = rows.flatMap((row) => {
    const result = unusedDiagnosticSchema.safeParse(row.diagnostic);
    if (
      !result.success ||
      result.data.category !== "lint/style/useConst" ||
      result.data.severity !== "warning"
    )
      return [];
    const location = result.data.location;
    const name = path.relative(root, path.resolve(root, location.path)).split(path.sep).join("/");
    if (!fragments.some((binding) => binding.sourcePath === name)) return [];
    return [{ row, name, location }];
  });
  if (!matches.length) return;
  const raw = new Map(
    nodeFunctionRoute.map(({ sourcePath }) => [
      sourcePath,
      readUnusedPhysicalSource(root, sourcePath),
    ]),
  );
  verifyNodeFunctionRoute(raw);
  for (const binding of fragments) {
    if (
      !run.snapshot.sources.some(
        (source) =>
          source.sourcePath === binding.sourcePath && source.sourceSha256 === binding.sourceSha256,
      )
    )
      throw new Error("bootstrap fragment not in raw scan");
  }
  const resource = assembleNodeFunctionResource(raw);
  const config = readUnusedPhysicalSource(root, "biome.json");
  if (resource.sha256 !== assembledSha || config.sha256 !== run.snapshot.configSha256)
    throw new Error("assembled bootstrap or config changed");
  const selected = verifyBootstrapLint(
    root,
    fs.mkdtempSync(path.join(directory, "bootstrap-")),
    resource.code,
  );
  if (
    selected.configSha256 !== run.snapshot.configSha256 ||
    selected.packageSha256 !== run.snapshot.packageSha256 ||
    selected.tools.native.sha256 !== run.snapshot.tools.native.sha256
  )
    throw new Error("bootstrap checker inputs changed");
  const mutations = fragments.map(({ sourcePath }) => ({
    sourcePath,
    names: assignmentNames(raw.get(sourcePath)?.code ?? ""),
  }));
  for (const { row, name, location } of matches) {
    const source = raw.get(name);
    if (!source) throw new Error("missing bootstrap declaration");
    const lines = new Lines(source.code);
    const symbol = declarationName(
      source.code,
      lines.biome(location.start.line, location.start.column),
      lines.biome(location.end.line, location.end.column),
    );
    if (!symbol) continue;
    const writer = mutations.find(
      ({ sourcePath, names }) => sourcePath !== name && names.has(symbol),
    );
    if (!writer) continue;
    row.status = "resolved";
    row.reasons.push(
      "Biome checked assembled bootstrap " +
        assembledSha +
        "; " +
        symbol +
        " assigned in " +
        writer.sourcePath,
    );
  }
}
