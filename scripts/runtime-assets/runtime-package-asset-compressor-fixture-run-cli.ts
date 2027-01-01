import fs from "node:fs";
import os from "node:os";
import path from "node:path";
export const temporaryRoots: string[] = [];
export function temporaryRoot(): string {
  const root = fs.realpathSync(
    fs.mkdtempSync(path.join(os.tmpdir(), "krr-runtime-generated-paths-")),
  );
  temporaryRoots.push(root);
  return root;
}
export function writeNames(root: string, names: string[]): void {
  for (const name of names) {
    const file = path.join(root, name);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, "names-only");
  }
}
