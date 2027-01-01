from __future__ import annotations

from collections.abc import Mapping, Sequence
import html_performance_memory_policy as memory
import verify_html_performance_evidence as gate


def _validated_samples(reports: Mapping[int, gate.JsonObject]) -> list[gate.JsonObject]:
    samples: list[gate.JsonObject] = []
    for pair in range(5):
        report = reports[pair]
        gate.require(report.get("measurement_executed") is True
                     and type(report.get("pair_index")) is int
                     and type(report.get("sample_count")) is int,
                     "report execution or pair metadata is invalid")
        samples.extend(gate._objects(report["samples"], "report samples"))
    return samples


def _proven_no_scroll(samples: Sequence[gate.JsonObject]) -> bool:
    return all(gate._is_proven_zero_scroll_full_y(
        sample, gate._object(gate._object(sample["phases"], "phases")["full_y"], "full-Y phase"),
    ) for sample in samples)


def _full_y_rss_matches_re_display(samples: Sequence[gate.JsonObject]) -> bool:
    """Require a no-op full-Y to retain the preceding display RSS exactly."""
    return len(samples) == memory.SAMPLE_COUNT and all(
        gate._integer(
            gate._object(gate._object(sample["phases"], "phases")["full_y"], "full-Y phase")
            ["peak_rss_bytes"],
            "full-Y peak RSS",
        )
        == gate._integer(
            gate._object(gate._object(sample["phases"], "phases")["re_display"], "re-display phase")
            ["peak_rss_bytes"],
            "re-display peak RSS",
        )
        for sample in samples
    )


def _phase_values(samples: Sequence[gate.JsonObject], phase: str, *,
                  no_scroll: bool) -> tuple[list[float], list[float]]:
    measured = [gate._phase_sample(sample, phase) for sample in samples]
    times, peaks = zip(*measured, strict=True)
    return [0.0] * len(times) if no_scroll else list(times), list(peaks)
