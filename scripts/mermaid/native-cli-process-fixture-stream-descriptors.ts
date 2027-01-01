import { expect } from "bun:test";
import fs from "node:fs";
export function streamDescriptors(filePath: string): number[] {
  const expected = fs.statSync(filePath);
  const descriptors: number[] = [];
  for (let fd = 0; fd < 1024; fd += 1) {
    try {
      const actual = fs.fstatSync(fd);
      if (actual.dev === expected.dev && actual.ino === expected.ino) descriptors.push(fd);
    } catch (error) {
      if (!(error instanceof Error) || !("code" in error) || error.code !== "EBADF") throw error;
    }
  }
  return descriptors;
}

export function onlyStreamDescriptor(filePath: string): number {
  const descriptors = streamDescriptors(filePath);
  expect(descriptors).toHaveLength(1);
  const descriptor = descriptors[0];
  if (descriptor === undefined) throw new Error("Expected an owned stream descriptor");
  return descriptor;
}
