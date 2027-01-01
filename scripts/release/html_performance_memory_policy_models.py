from __future__ import annotations
from dataclasses import dataclass
from html_performance_paired_stats import PairedRegressionResult
LEGACY_POLICY_VERSION = "html-memory-v2"
PREVIOUS_POLICY_VERSION = "html-memory-v3"
POLICY_VERSION = "html-memory-v4"
ZERO_SCROLL_POLICY_VERSION = "html-memory-v5"
CUMULATIVE_RSS_POLICY_VERSION = "html-memory-v6"
INCREMENTAL_RSS_POLICY_VERSION = "html-memory-v7"
CURRENT_ACCEPTANCE_POLICY_VERSION = INCREMENTAL_RSS_POLICY_VERSION
NO_SCROLL_TIMING_POLICY_VERSIONS = (
    ZERO_SCROLL_POLICY_VERSION,
    CUMULATIVE_RSS_POLICY_VERSION,
    INCREMENTAL_RSS_POLICY_VERSION,
)
REASSESSMENT_POLICY_VERSIONS = (
    POLICY_VERSION,
    ZERO_SCROLL_POLICY_VERSION,
    CUMULATIVE_RSS_POLICY_VERSION,
    CURRENT_ACCEPTANCE_POLICY_VERSION,
)
SUPPORTED_POLICY_VERSIONS = (
    LEGACY_POLICY_VERSION, PREVIOUS_POLICY_VERSION, POLICY_VERSION, ZERO_SCROLL_POLICY_VERSION,
    CUMULATIVE_RSS_POLICY_VERSION,
    INCREMENTAL_RSS_POLICY_VERSION,
)
SAMPLE_COUNT = 25
MIB = 1024 * 1024
SMALL_PEAK_BYTES = MIB
SMALL_PEAK_RATIO = 0.05
MAX_PEAK_BYTES = 8 * MIB
MAX_PEAK_RATIO = 0.25
MIN_SPEEDUP_RATIO = 0.10
MIN_SPEEDUP_MS = 1.0
RETENTION_BYTES = MIB
RETENTION_RATIO = 0.05
TREND_FAMILY_COMPARISONS = 84 * 2
TREND_FAMILY_ALPHA = 0.05
TREND_ALPHA = TREND_FAMILY_ALPHA / TREND_FAMILY_COMPARISONS
SCIPY_VERSION = "1.18.1"
@dataclass(frozen=True)
class PeakDelta:
    baseline: float
    candidate: float
    delta_bytes: float
    delta_ratio: float
@dataclass(frozen=True)
class PeakPhaseResult:
    version: str
    median: PeakDelta
    p95: PeakDelta
    maximum: PeakDelta
    time_regression: PairedRegressionResult
    speed_improvement: PairedRegressionResult
    median_speedup_ms: float
    median_speedup_ratio: float
    category: str
    peak_allowed: bool
@dataclass(frozen=True)
class Trend:
    tau: float | None
    p_value: float | None
    significant_upward: bool
@dataclass(frozen=True)
class RetentionResult:
    version: str
    trend_family_comparisons: int
    trend_family_alpha: float
    trend_alpha: float
    initial_median: float
    final_median: float
    delta_bytes: float
    budget_bytes: float
    overall_trend: Trend
    final_trend: Trend
    final_window_increase: bool
    retention_allowed: bool
