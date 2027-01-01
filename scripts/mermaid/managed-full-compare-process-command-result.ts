import fs from "node:fs";
import path from "node:path";
import { fileSha256 } from "./mermaid-pair-manifest";
export interface ManagedToolPin {
  kind: "bun" | "python3";
  path: string;
  sha256: string;
}
export interface ManagedCommandRoute {
  kind: ManagedToolPin["kind"];
  script: string;
}
export interface ManagedCommandResult {
  label: string;
  argv: string[];
  cwd: string;
  stdoutPath: string;
  stderrPath: string;
  exitPath: string;
  exitCode: number | null;
  signal: NodeJS.Signals | null;
  spawnError: string | null;
}
export function validateManagedCommand(argv: string[], tool: ManagedToolPin): ManagedCommandRoute {
  if (
    argv.length === 0 ||
    argv.some((argument) => argument.includes("\0")) ||
    argv[0] !== tool.path ||
    !path.isAbsolute(tool.path) ||
    !/^[a-f0-9]{64}$/.test(tool.sha256)
  ) {
    throw new Error("Managed full-run command argv or tool pin is invalid");
  }
  const script = tool.kind === "bun" ? argv[2] : argv[1];
  const route = managedCommandRoute(script ?? "");
  const expectedHeader = tool.kind === "bun" ? ["run", route.script] : [route.script];
  if (
    route.kind !== tool.kind ||
    JSON.stringify(argv.slice(1, 1 + expectedHeader.length)) !== JSON.stringify(expectedHeader)
  ) {
    throw new Error("Managed command does not match its fixed Bun/Python script route");
  }
  return route;
}
function managedCommandRoute(script: string): ManagedCommandRoute {
  switch (script) {
    case "scripts/mermaid/produce_native_cli_build_receipt.py":
    case "scripts/mermaid/produce_raster_process_evidence.py":
    case "scripts/release/verify_html_performance_evidence.py":
      return { kind: "python3", script };
    case "scripts/mermaid/raster-production-session.ts":
    case "scripts/mermaid/native-render-provenance.ts":
    case "scripts/mermaid/raster-comparison-binding.ts":
    case "scripts/mermaid/reference-compare.ts":
      return { kind: "bun", script };
    default:
      throw new Error("Managed command script is not in the fixed producer route set");
  }
}
export function resolveManagedTool(
  tool: ManagedToolPin,
  pathSnapshot: string,
): { name: ManagedToolPin["kind"]; path: string } {
  const resolved = Bun.which(tool.kind, { PATH: pathSnapshot });
  if (!resolved || !path.isAbsolute(resolved)) {
    throw new Error("Pinned managed command tool is not available through PATH");
  }
  let canonical: string;
  try {
    canonical = fs.realpathSync(resolved);
    const stat = fs.lstatSync(canonical);
    if (
      !stat.isFile() ||
      (stat.mode & 0o111) === 0 ||
      canonical !== tool.path ||
      fileSha256(canonical) !== tool.sha256
    ) {
      throw new Error("resolved tool does not match the request pin");
    }
  } catch {
    throw new Error("Pinned managed command tool does not match its PATH resolution");
  }
  return { name: tool.kind, path: canonical };
}
export function writeExclusive(filePath: string, value: unknown): void {
  fs.writeFileSync(filePath, `${JSON.stringify(value, null, 2)}\n`, {
    flag: "wx",
    mode: 0o600,
  });
}
