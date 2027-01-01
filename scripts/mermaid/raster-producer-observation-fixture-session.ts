import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { rasterSha256 } from "./raster-production-binding";

// 実browser/CDP/OS adapterを呼ばない。ここで使うPIDとDOMは合成単位入力である。
const configuredRoot = process.env.MERMAID_RASTER_PRODUCER_TEST_ROOT;
const allowedParents = [fs.realpathSync(os.tmpdir()), fs.realpathSync(path.resolve("tmp"))];
function fixtureParent() {
  let fixtureParent = fs.realpathSync(os.tmpdir());
  if (configuredRoot !== undefined) {
    if (!path.isAbsolute(configuredRoot)) {
      throw new Error(
        "MERMAID_RASTER_PRODUCER_TEST_ROOT must be an absolute existing TMP directory",
      );
    }
    fixtureParent = fs.realpathSync(configuredRoot);
    const isScoped = allowedParents.some((allowed) => {
      const relative = path.relative(allowed, fixtureParent);
      return (
        relative === "" ||
        (!relative.startsWith(`..${path.sep}`) && relative !== ".." && !path.isAbsolute(relative))
      );
    });
    if (!isScoped) {
      throw new Error(
        "MERMAID_RASTER_PRODUCER_TEST_ROOT must remain under an approved TMP directory",
      );
    }
  }
  return fixtureParent;
}
export const root = fs.mkdtempSync(
  path.join(fixtureParent(), "katana-mermaid-raster-producer-test-"),
);
export function processSample() {
  return {
    schema: "katana-macos-owned-browser-process-v1",
    platform: "darwin",
    beforeEndEqual: true,
    browser: {
      pid: 103,
      parentPid: 102,
      startIdentity: "unit-browser",
      executablePath: "/unit/browser",
      argv: ["/unit/browser", "--unit"],
    },
    producer: { pid: 101, parentPid: 100, startIdentity: "unit-producer" },
    collector: { pid: 104, parentPid: 101, startIdentity: "unit-collector" },
    parentChain: [
      { pid: 102, parentPid: 101, startIdentity: "unit-driver" },
      { pid: 101, parentPid: 100, startIdentity: "unit-producer" },
    ],
  };
}
export function sessionFixture() {
  const directory = fs.mkdtempSync(path.join(root, "unit-")),
    outputDir = path.join(directory, "output");
  fs.mkdirSync(outputDir);
  const endpoints = (["producer", "playwright", "lock", "runtime", "font", "config"] as const).map(
    (kind) => {
      const filePath = path.join(directory, kind);
      fs.writeFileSync(filePath, `unit ${kind}`);
      return { name: kind, kind, version: "unit-only", path: filePath };
    },
  );
  const runtimeEndpoint = endpoints[3];
  if (runtimeEndpoint === undefined) throw new Error("Missing synthetic runtime endpoint");
  const options = {
    role: "official" as const,
    attempt: outputDir,
    outputDir,
    nonce: "unit-fresh-nonce",
    inventory: ["unit"],
    observerPython: runtimeEndpoint.path,
    endpoints,
  };
  const config = {
    schema: "katana-mermaid-raster-producer-input-v1",
    diagnosticOnly: true,
    accepted: false,
    ...options,
  };
  const configPath = path.join(directory, "external-input.json");
  const save = () => {
    const bytes = Buffer.from(JSON.stringify(config));
    fs.writeFileSync(configPath, bytes);
    return rasterSha256(bytes);
  };
  return { options, config, configPath, save, outputDir, directory };
}
export function officialSeedFixture(
  f: ReturnType<typeof sessionFixture>,
  slugs = ["alpha", "zeta"],
) {
  const directory = fs.mkdtempSync(path.join(f.directory, "official-seed-")),
    fixturesDir = path.join(directory, "fixtures"),
    attempt = path.join(directory, "attempt"),
    outputDir = path.join(directory, "output"),
    seedOptionsPath = path.join(directory, "seed-options.json"),
    configPath = path.join(directory, "official-session.json");
  fs.mkdirSync(fixturesDir);
  for (const slug of slugs) {
    fs.writeFileSync(
      path.join(fixturesDir, `${slug}.md`),
      `# ${slug}\n\n\`\`\`mermaid\nclassDiagram\n\`\`\`\n`,
    );
  }
  fs.mkdirSync(attempt);
  fs.mkdirSync(outputDir);
  fs.writeFileSync(
    seedOptionsPath,
    JSON.stringify({
      schema: "katana-mermaid-raster-session-seed-v1",
      observerPython: f.options.observerPython,
      endpoints: f.options.endpoints.filter((row) => row.kind !== "config"),
    }),
  );
  return { directory, fixturesDir, attempt, outputDir, seedOptionsPath, configPath };
}
export function runOfficialSeedCli(
  input: ReturnType<typeof officialSeedFixture>,
  extraArgs: string[] = [],
) {
  return Bun.spawnSync([
    "bun",
    path.join(import.meta.dir, "raster-production-session.ts"),
    "--seed-official",
    "--seed-options",
    input.seedOptionsPath,
    "--fixtures",
    input.fixturesDir,
    "--attempt",
    input.attempt,
    "--output",
    input.outputDir,
    "--config",
    input.configPath,
    ...extraArgs,
  ]);
}
