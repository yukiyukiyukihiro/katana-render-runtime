export const source = "a".repeat(64);
export const binary = "b".repeat(64);
export const reference = "c".repeat(64);
export const viewport = { width: 1280, height: 100, scale: 1 };
export const expected = {
  profile: "stage90",
  threshold: 90,
  sourceSha256: source,
  binarySha256: binary,
  images: [
    {
      key: "case/1280x100@1/initial/scroll/0",
      caseId: "case",
      viewport,
      state: "initial",
      kind: "scroll",
      actualScrollY: 0,
      maxScrollY: 100,
      viewportHeight: 100,
      sourceSha256: source,
      referenceSha256: reference,
    },
    {
      key: "case/1280x100@1/initial/scroll/bottom",
      caseId: "case",
      viewport,
      state: "initial",
      kind: "scroll",
      actualScrollY: 100,
      maxScrollY: 100,
      viewportHeight: 100,
      sourceSha256: source,
      referenceSha256: reference,
    },
  ],
  tocKeys: [],
  performance: {
    environment: "ci",
    conditionId: "fixture",
    phases: [
      {
        name: "cold",
        baselineMs: 100,
        baselineMemoryBytes: 1000,
        observedMs: 100,
        observedMemoryBytes: 1000,
        measurementPairs: 1,
      },
      {
        name: "warm",
        baselineMs: 100,
        baselineMemoryBytes: 1000,
        observedMs: 100,
        observedMemoryBytes: 1000,
        measurementPairs: 1,
      },
      {
        name: "re-display",
        baselineMs: 100,
        baselineMemoryBytes: 1000,
        observedMs: 100,
        observedMemoryBytes: 1000,
        measurementPairs: 1,
      },
      {
        name: "full-Y",
        baselineMs: 100,
        baselineMemoryBytes: 1000,
        observedMs: 100,
        observedMemoryBytes: 1000,
        measurementPairs: 1,
      },
      {
        name: "post-operation",
        baselineMs: 100,
        baselineMemoryBytes: 1000,
        observedMs: 100,
        observedMemoryBytes: 1000,
        measurementPairs: 1,
      },
    ],
  },
};
export function stage() {
  return {
    profile: "stage90",
    threshold: 90,
    sourceSha256: source,
    binarySha256: binary,
    images: expected.images.map((image) => ({
      ...image,
      rmseScore: 92,
      maeScore: 91,
      binarySha256: binary,
      targetVisible: true,
      operationState: "matched",
      evidenceId: image.key,
    })),
    performance: {
      environment: "ci",
      conditionId: "fixture",
      phases: expected.performance.phases.map((phase) => ({
        ...phase,
        observedMs: 100,
        observedMemoryBytes: 1000,
        measurementPairs: 1,
      })),
    },
  };
}
