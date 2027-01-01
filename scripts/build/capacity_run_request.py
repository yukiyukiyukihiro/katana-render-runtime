from __future__ import annotations
import capacity_values

import os
import re
import cargo_capacity_guard_state as capacity_state

from capacity_check_domain import check_domain_retained_profiles
from capacity_policy import DEFAULT_FACTOR
from capacity_references import collect_protected_references
from capacity_run import CapacityRun
from capacity_values import _text


def _request(job: CapacityRun) -> None:
    job.require_capacity = bool(getattr(job.args, "require_capacity", False))
    if job.require_capacity and job.args.command:
        raise RuntimeError("--require-capacity is only valid for a no-child admission")
    job.metadata_only_alias_cache = bool(getattr(job.args, "library_alias_cache_metadata_only", False))
    job.archives_only_alias_cache = bool(getattr(job.args, "library_alias_cache_archives_only", False))
    if job.metadata_only_alias_cache and not getattr(job.args, "library_alias_cache", False):
        raise RuntimeError("library alias metadata-only mode requires --library-alias-cache")
    if job.archives_only_alias_cache and not getattr(job.args, "library_alias_cache", False):
        raise RuntimeError("library alias archives-only mode requires --library-alias-cache")
    if job.metadata_only_alias_cache and job.archives_only_alias_cache:
        raise RuntimeError("library alias metadata-only and archives-only modes are mutually exclusive")
    if getattr(job.args, "library_alias_cache", False) and os.environ.get("RUSTFLAGS") != "-D warnings":
        raise RuntimeError("library alias cache requires the standard RUSTFLAGS=-D warnings")
    job.native_enabled = ("KRR_NATIVE_CLI_GUARD_REQUEST" in os.environ
                      or "KRR_NATIVE_CLI_GUARD_REQUEST_SHA256" in os.environ)
    coverage_collection_value = getattr(job.args, "coverage_collection_domain", None)
    coverage_diagnostic_value = getattr(job.args, "coverage_diagnostic_domain", None)
    if job.native_enabled:
        from cargo_capacity_guard_native_cli_observation import validate_request
        job.native_root = capacity_values._root()
        job.native_admission = validate_request(job.native_root, job.args.command, os.environ)
        if (job.args.dry_run or getattr(job.args, "coverage_domain", None) is not None
            or coverage_collection_value is not None or coverage_diagnostic_value is not None
            or getattr(job.args, "retain_build_profile", None) != "debug"
            or getattr(job.args, "retain_profile", [])
            or job.args.state not in (None, str(job.native_admission.state))
            or job.args.factor != DEFAULT_FACTOR
            or job.args.target not in (None, str(job.native_root / "target"))
            or job.args.target_dir not in (None, str(job.native_root / "target"))):
            raise RuntimeError("native observation requires the canonical retained CLI build")
        native_refs = collect_protected_references(
            getattr(job.args, "protected_ref", []), os.environ.get("CARGO_CAPACITY_PROTECTED_REFS"),
        )
        if native_refs != job.native_admission.protected:
            raise RuntimeError("guard protected references differ from native admission")
    job.coverage_value = getattr(job.args, "coverage_domain", None)
    if sum(value is not None for value in (job.coverage_value, coverage_collection_value,
                                           coverage_diagnostic_value)) > 1:
        raise RuntimeError("coverage modes are mutually exclusive")
    if coverage_collection_value is not None:
        job.coverage_value = coverage_collection_value
    job.coverage_collection = coverage_collection_value is not None
    job.coverage_diagnostic = coverage_diagnostic_value is not None
    if job.coverage_diagnostic:
        job.coverage_value = coverage_diagnostic_value
    job.check_value = getattr(job.args, "check_domain", None)
    try:
        configured_factor = float(os.environ.get("CARGO_CAPACITY_FACTOR", str(DEFAULT_FACTOR)))
    except ValueError as error:
        raise RuntimeError("capacity factor must be numeric") from error
    retained_check_profiles = getattr(job.args, "retain_profile", [])
    if job.check_value is not None and retained_check_profiles:
        check_domain_retained_profiles(
            capacity_values._root(), _text(job.check_value, "check domain"), retained_check_profiles,
        )
    if job.check_value is not None and (job.native_enabled or job.coverage_value is not None
                                    or getattr(job.args, "library_alias_cache", False)
                                    or getattr(job.args, "retain_build_profile", None) is not None):
        raise RuntimeError("check domain cannot be combined with another ownership mode")
    if job.check_value is not None and (
            job.args.factor != DEFAULT_FACTOR
            or configured_factor != DEFAULT_FACTOR
            or job.args.state not in (None, str(capacity_values._root() / capacity_state.REFERENCE_STATE_PATH))
            or getattr(job.args, "expected_state_sha256", None) is not None):
        raise RuntimeError("check domain requires the existing canonical capacity state and factor")
    job.expected_value = getattr(job.args, "expected_state_sha256", None)
    if job.coverage_value is not None:
        expected_environment = os.environ.get("CARGO_CAPACITY_EXPECTED_STATE_SHA256")
        if expected_environment is not None:
            if not re.fullmatch(r"[a-f0-9]{64}", expected_environment):
                raise RuntimeError("coverage expected state environment SHA256 is invalid")
            if job.expected_value is not None and job.expected_value != expected_environment:
                raise RuntimeError("coverage expected state CLI/environment SHA256 conflict")
            job.expected_value = expected_environment
