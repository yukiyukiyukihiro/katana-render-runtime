import { installPageMetrics } from "./official-raw-page-metrics";
import type { PageHandle } from "./official-renderer-types";
export async function installRawMetricsObserver(page: PageHandle): Promise<void> {
  await page.evaluate(installPageMetrics);
}
