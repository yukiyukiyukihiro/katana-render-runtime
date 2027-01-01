from __future__ import annotations
import capacity_swiftpm
import cargo_capacity_guard_lock

from functools import partial
from cargo_capacity_guard_lock import (EvictionReport)

from capacity_baseline import load_state
from capacity_cleanup_result import record_cleanup_result
from capacity_run import CapacityRun
from capacity_values import _array, _integer, _number


def _cleanup(job: CapacityRun) -> None:
    if job.report["over_capacity"] and job.coverage_report and not job.retained_root_collection:
        # WHY: rootの計測profile全体を保持できないreportは閉包を保てないため、cleanupせず拒否する。
        job.report["clean_skipped"] = "coverage-artifacts-retained"
    elif job.report["over_capacity"]:
        cleanup_goal = int(_number(job.report["baseline_bytes"], "baseline bytes"))
        job.report["active_sweep_maxsize_bytes"] = cleanup_goal
        job.report["cleanup_goal_bytes"] = cleanup_goal
        job.report["cleanup_goal_reached"] = False
        busy = cargo_capacity_guard_lock.busy_processes(job.target, job.root)
        if busy:
            job.report["clean_skipped"] = "busy"
            job.report["busy_processes"] = busy
        else:
            try:
                with cargo_capacity_guard_lock.ProfileLocks(job.target) as epoch:
                    epoch.input_check = job.selected_input_check
                    busy = cargo_capacity_guard_lock.busy_processes(job.target, job.root)
                    if busy:
                        job.report["clean_skipped"] = "busy"
                        job.report["busy_processes"] = busy
                    else:
                        if job.expected_state_sha256 is not None:
                            load_state(job.state_path, job.expected_state_sha256)
                        eviction = (partial(cargo_capacity_guard_lock.evict_artifacts, library_alias_ownership=job.library_alias)
                                    if job.library_alias is not None else cargo_capacity_guard_lock.evict_artifacts)
                        current_bytes = _integer(job.report["current_bytes"], "current bytes")
                        def evict_with_goal(maxsize_bytes: int) -> tuple[int, EvictionReport]:
                            return eviction(
                                job.target, maxsize_bytes, current_bytes, job.args.dry_run,
                                job.protected_refs, epoch, incremental_prefixes=job.incremental_prefixes,
                                inactive_prefixes=job.inactive_prefixes or (), retained_profiles=job.retained_profiles,
                                auxiliary_only_profiles=job.auxiliary_only_profiles,
                                unselected_incremental_prefixes=job.unselected_prefixes,
                                selected_package_profiles=job.selected_package_profiles,
                                build_script_ownership=job.owned_scripts,
                                selected_cache_ownership=job.selected_cache,
                            )
                        code, details = evict_with_goal(cleanup_goal)
                        retry_message = "insufficient closed inactive artifact capacity; active profiles retained"
                        retryable_shortfall = (
                            not job.args.dry_run
                            and not job.auxiliary_only_profiles
                            and code == 1
                            and details.get("error") == retry_message
                            and details.get("deleted_files") == 0
                            and details.get("staged_paths") == []
                            and details.get("invalidated_profiles") == []
                            and capacity_swiftpm.size_bytes(job.target) == current_bytes
                        )
                        if retryable_shortfall:
                            # soft goal未達の安全な選択拒否だけを、同じepochでhard capへ一度だけ再評価する。
                            attempts = _array(job.report.get("cleanup_attempts", []), "cleanup attempts")
                            attempts.append({
                                "attempt": len(attempts) + 1,
                                "maxsize_bytes": cleanup_goal,
                                "exit_code": code,
                                "output": retry_message,
                                "classification": "closed-inactive-shortfall",
                                "no_mutation": True,
                                "staged_paths": [],
                                "invalidated_profiles": [],
                                "pre_clean_bytes": current_bytes,
                                "post_clean_bytes": current_bytes,
                                "actual_removed_bytes": 0,
                                "eviction_details": details,
                                "dry_run": False,
                            })
                            job.report["cleanup_attempts"] = attempts
                            epoch.verify()
                            if job.expected_state_sha256 is not None:
                                load_state(job.state_path, job.expected_state_sha256)
                            if cargo_capacity_guard_lock.busy_processes(job.target, job.root):
                                raise RuntimeError("capacity cleanup became busy before hard-cap retry")
                            if capacity_swiftpm.size_bytes(job.target) != current_bytes:
                                raise RuntimeError("capacity cleanup changed before hard-cap retry")
                            hard_cleanup_goal = int(_number(job.report["threshold_bytes"], "threshold bytes"))
                            job.report["active_sweep_maxsize_bytes"] = hard_cleanup_goal
                            code, details = evict_with_goal(hard_cleanup_goal)
                            job.report["finite_cleanup"] = details
                            record_cleanup_result(
                                job.report, job.target, code, "finite artifact eviction after soft-goal shortfall", job.args.dry_run,
                            )
                            job.report["cleanup_goal_bytes"] = cleanup_goal
                            post_clean = job.report.get("post_clean_bytes")
                            job.report["cleanup_goal_reached"] = (
                                isinstance(post_clean, int) and not isinstance(post_clean, bool)
                                and post_clean <= cleanup_goal
                            )
                            if code == 0 and job.report.get("remaining_over_capacity") is False:
                                job.report["cleanup_status"] = (
                                    "completed" if job.report["cleanup_goal_reached"] else "incomplete"
                                )
                        else:
                            job.report["finite_cleanup"] = details
                            record_cleanup_result(
                                job.report, job.target, code, "finite artifact eviction", job.args.dry_run,
                            )
                        epoch.verify()
            except BlockingIOError as error:
                job.report["clean_skipped"] = "cargo-lock-busy"
                job.report["busy_lock"] = str(error)
            if (
                not job.args.dry_run
                and job.report.get("cleanup_status") == "completed"
                and job.report.get("cleanup_attempts")
            ):
                job.removed = ["finite artifact eviction"]
