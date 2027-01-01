export type CatalogMode = "visual" | "script";
export interface CatalogCase {
  id: string;
  fixture: string;
  mode: CatalogMode;
  features: string[];
  boundaryStates?: string[];
  expectedStateId?: string;
}
export interface FeatureCatalog {
  schemaVersion: number;
  threshold: number;
  visualAspects: CatalogCase[];
  scriptCases: CatalogCase[];
  coveragePolicy: {
    representativeSamplesAreInsufficient: boolean;
    unmappedFixtureIsFailure: boolean;
    unrunCaseIsFailure: boolean;
    unsupportedIsUnverified: boolean;
    wptFullConformanceClaim: boolean;
  };
}
export type FeatureResultStatus = "passed" | "failed" | "unverified";
export interface FeatureCaseResult {
  caseId: string;
  status: FeatureResultStatus;
  features: Record<string, FeatureResultStatus>;
}
