export interface RasterSessionConfigInput {
  templateConfigPath: string;
  templateConfigSha256: string;
  fixturesDir: string;
  attempt: string;
  outputDir: string;
  configPath: string;
}
export interface OfficialRasterSessionSeedInput {
  seedOptionsPath: string;
  fixturesDir: string;
  attempt: string;
  outputDir: string;
  configPath: string;
}
