import { afterAll, expect, setDefaultTimeout, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { verifyRustFactsHost } from "./runtime-rust-facts-host";
import {
  fixture,
  fixtureParents,
  input,
  repin,
} from "./runtime-rust-facts-host-freshness-fixture-tool-proxy";
import {
  currentRustFactsHostInputs,
  hostFileRecord,
  resolveRustFactsHostJust,
} from "./runtime-rust-facts-host-inputs";
export function registerProcessPlatformWin32Just(): void {
  // 実Nodeを起動するツール解決でも、I/O負荷で標準の5秒を超えた。
  setDefaultTimeout(15_000);
  afterAll(() => {
    for (const directory of fixtureParents) fs.rmSync(directory, { recursive: true, force: true });
  });
  test.skipIf(process.platform === "win32")(
    "Just alias keeps invocation identity and detects dispatcher and executable changes",
    () => {
      const f = fixture();
      const native = input(
        f,
        "just-fixture/native",
        '#!/bin/sh\n[ "$1" = "--evaluate" ] && [ "$2" = "NATIVE_JUST_EXECUTABLE" ] || exit 7\nprintf "%s%s" "$0" "$HOST_TEST_SUFFIX"\n',
      );
      const dispatcher = input(
        f,
        "just-fixture/dispatcher",
        '#!/bin/sh\nexec "$HOST_TEST_JUST" "$@"\n',
      );
      fs.chmodSync(native, 0o755);
      fs.chmodSync(dispatcher, 0o755);
      const alias = path.join(f.root, "just-fixture/just");
      fs.symlinkSync(dispatcher, alias);
      const environment = {
        ...process.env,
        PATH: `${path.dirname(alias)}${path.delimiter}${process.env.PATH ?? ""}`,
        HOST_TEST_JUST: native,
        HOST_TEST_SUFFIX: "",
      };
      const first = resolveRustFactsHostJust(f.root, environment);
      expect(first.invocationPath).toBe(alias);
      expect(first.launcher).toEqual(hostFileRecord(dispatcher));
      expect(first.executable).toEqual(hostFileRecord(native));
      for (const suffix of ["\n", "\r\n"])
        expect(
          resolveRustFactsHostJust(f.root, { ...environment, HOST_TEST_SUFFIX: suffix }),
        ).toEqual(first);
      for (const suffix of ["\n\n", "\nextra", "\r"])
        expect(() =>
          resolveRustFactsHostJust(f.root, { ...environment, HOST_TEST_SUFFIX: suffix }),
        ).toThrow("Just resolution differs");
      f.value.inputs = currentRustFactsHostInputs(
        f.root,
        f.metadata,
        { ...f.value.inputs.tools, just: first },
        environment,
      );
      for (const proof of [f.value.metadataBefore, f.value.build, f.value.metadataAfter]) {
        proof.argv[0] = alias;
        const name = path.basename(proof.stdout.path, ".stdout");
        fs.writeFileSync(
          path.join(path.dirname(proof.stdout.path), `${name}.process.json`),
          JSON.stringify(proof),
        );
      }
      fs.writeFileSync(f.receipt, JSON.stringify(f.value));
      expect(() => verifyRustFactsHost(f.root, f.receipt, environment)).not.toThrow();
      fs.appendFileSync(dispatcher, "# changed dispatcher\n");
      expect(resolveRustFactsHostJust(f.root, environment).launcher.sha256).not.toBe(
        first.launcher.sha256,
      );
      expect(() => verifyRustFactsHost(f.root, f.receipt, environment)).toThrow("stale");
      f.value.inputs = currentRustFactsHostInputs(
        f.root,
        f.metadata,
        f.value.inputs.tools,
        environment,
      );
      fs.writeFileSync(f.receipt, JSON.stringify(f.value));
      expect(() => verifyRustFactsHost(f.root, f.receipt, environment)).not.toThrow();
      fs.appendFileSync(native, "# changed native\n");
      expect(resolveRustFactsHostJust(f.root, environment).executable.sha256).not.toBe(
        first.executable.sha256,
      );
      expect(() => verifyRustFactsHost(f.root, f.receipt, environment)).toThrow("stale");
    },
  );
  test.each(["tmp", "target", "__pycache__", ".git"])(
    "compiled package input under src/%s remains in freshness closure",
    (name) => {
      const f = fixture();
      const file = input(f, `dependency/src/${name}/part.rs`, "pub const VALUE: u8 = 1;\n");
      input(f, "dependency/src/lib.rs", `#[path = "${name}/part.rs"] mod part;\n`);
      repin(f);
      expect(f.value.inputs.files).toContainEqual(hostFileRecord(file));
      expect(() => verifyRustFactsHost(f.root, f.receipt)).not.toThrow();
      fs.writeFileSync(file, "pub const VALUE: u8 = 2;\n");
      expect(() => verifyRustFactsHost(f.root, f.receipt)).toThrow("stale");
    },
  );
  test.each(["tmp", "target", "__pycache__", ".git"])(
    "new compiled package input under src/%s invalidates prepared host",
    (name) => {
      const f = fixture();
      input(f, `dependency/src/${name}/part.rs`, "pub const VALUE: u8 = 1;\n");
      expect(() => verifyRustFactsHost(f.root, f.receipt)).toThrow("stale");
    },
  );
  test.each([
    ["rust-toolchain", 1],
    ["rust-toolchain.toml", 1],
    ["rust-toolchain", 2],
    ["rust-toolchain.toml", 2],
  ] as const)(
    "ancestor %s at depth %s create, change and removal are distinct input changes",
    (name, depth) => {
      const f = fixture(true);
      const ancestor = depth === 1 ? path.dirname(f.root) : path.dirname(path.dirname(f.root));
      const file = path.join(ancestor, name);
      fs.writeFileSync(
        file,
        name.endsWith("toml") ? '[toolchain]\nchannel = "stable"\n' : "stable\n",
      );
      try {
        expect(() => verifyRustFactsHost(f.root, f.receipt)).toThrow("stale");
        repin(f);
        expect(f.value.inputs.files).toContainEqual(hostFileRecord(file));
        fs.appendFileSync(file, "\n# changed\n");
        expect(() => verifyRustFactsHost(f.root, f.receipt)).toThrow("stale");
        repin(f);
        fs.unlinkSync(file);
        expect(() => verifyRustFactsHost(f.root, f.receipt)).toThrow("stale");
      } finally {
        if (fs.existsSync(file)) fs.unlinkSync(file);
      }
    },
  );
}
