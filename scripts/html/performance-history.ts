import {
  type PerformanceHistory,
  type PerformanceHistoryRecord,
  performanceHistorySchema,
  selectReference,
} from "./performance-history-schema";

export {
  type PerformanceHistory,
  type PerformanceHistoryRecord,
  parsePerformanceHistory,
  performanceHistorySchema,
  readPerformanceHistory,
} from "./performance-history-schema";
export function activeReference(history: PerformanceHistory): PerformanceHistoryRecord {
  const validated = performanceHistorySchema.parse(history);
  return selectReference(validated);
}
