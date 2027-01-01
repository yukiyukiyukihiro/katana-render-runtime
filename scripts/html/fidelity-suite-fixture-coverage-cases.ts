type CoverageCase = {
  name: string;
  results: { chromeScrollY: number; krrScrollY: number; passed: boolean; error?: string }[];
  expectedPassed: boolean;
};
export function coverageCases(): CoverageCase[] {
  return [
    {
      name: "complete coverage",
      results: [
        { chromeScrollY: 0, krrScrollY: 0, passed: true },
        { chromeScrollY: 400, krrScrollY: 400, passed: true },
        { chromeScrollY: 800, krrScrollY: 800, passed: true },
        { chromeScrollY: 1_000, krrScrollY: 1_000, passed: true },
      ],
      expectedPassed: true,
    },
    {
      name: "coverage gap",
      results: [{ chromeScrollY: 0, krrScrollY: 0, passed: true }],
      expectedPassed: false,
    },
    {
      name: "capture sentinel",
      results: [{ chromeScrollY: -1, krrScrollY: 0, passed: false, error: "Chrome timeout" }],
      expectedPassed: false,
    },
    {
      name: "invalid NaN metadata",
      results: [{ chromeScrollY: Number.NaN, krrScrollY: 0, passed: true }],
      expectedPassed: false,
    },
    {
      name: "invalid KRR NaN metadata",
      results: [{ chromeScrollY: 0, krrScrollY: Number.NaN, passed: true }],
      expectedPassed: false,
    },
  ];
}
