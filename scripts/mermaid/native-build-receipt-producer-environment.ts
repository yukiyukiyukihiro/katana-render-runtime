import path from "node:path";
import type { FileRecord } from "./native-build-receipt-summary";
export function validateProducerEnvironment(
  environment: { [key: string]: string },
  request: FileRecord,
  codePins: FileRecord[],
  python: FileRecord,
  protectionEnvironment?: string,
) {
  const producerKeys = ["CARGO", "KRR_BUILD_OBSERVER_REQUEST", "PYTHONDONTWRITEBYTECODE"];
  const cargoKeys = [
    "PATH",
    "HOME",
    "USER",
    "LOGNAME",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "TERM",
    "TMPDIR",
    "SHELL",
    "RUSTFLAGS",
  ];
  if (protectionEnvironment !== undefined) {
    cargoKeys.push("CARGO_CAPACITY_PROTECTED_REFS");
    if (environment.CARGO_CAPACITY_PROTECTED_REFS !== protectionEnvironment) {
      throw new Error("Native build protection environment differs from its verified registry");
    }
  }
  const scripts = codePins.filter((item) => path.basename(item.path) === "cargo_observer.py");
  if (
    scripts.length !== 1 ||
    environment.PYTHONDONTWRITEBYTECODE !== "1" ||
    environment.KRR_BUILD_OBSERVER_REQUEST !== request.path ||
    environment.CARGO !== `${python.path} ${scripts[0]?.path}` ||
    Object.keys(environment).some((key) => !cargoKeys.includes(key) && !producerKeys.includes(key))
  ) {
    throw new Error("Native build environment does not match the pinned Cargo observer setup");
  }
  const child = removeObserverEnvironment(environment);
  if (
    child.PATH === undefined ||
    child.HOME === undefined ||
    child.RUSTFLAGS !== "-D warnings" ||
    Object.keys(child).some((key) => !cargoKeys.includes(key))
  ) {
    throw new Error("Native Cargo child environment includes unsupported or missing settings");
  }
}
export function removeObserverEnvironment(environment: { [key: string]: string }) {
  const producerKeys = new Set(["CARGO", "KRR_BUILD_OBSERVER_REQUEST", "PYTHONDONTWRITEBYTECODE"]);
  return Object.fromEntries(Object.entries(environment).filter(([key]) => !producerKeys.has(key)));
}
