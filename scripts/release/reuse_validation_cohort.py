from __future__ import annotations

import hashlib
from pathlib import Path

from reuse_binary_migration import reviewed_same_binary_self
from reuse_format_records import _COHORT_PREDECESSORS, _FORMAT_CHANGES, _PROMOTION_CHANGES, _TEST_CHANGES
from reuse_frozen_ci import frozen_release_ci_change
from reuse_launcher_records import (
    _BUDGET_TARGETS, _FACT_CACHE_CHANGES, _JUST_LAUNCHER_CHANGES, _REVIEWED_PROGRAM_CHANGES,
)
from reuse_transfer_contract import known_auth_program_change
from reuse_validation_changes import (
    FROZEN_RELEASE_PREFLIGHT_CHANGES, VALIDATION_COHORT_ADDITIONS, VALIDATION_COHORT_CHANGES,
)


def validation_cohort_change(path: str, old: tuple[str, int] | None,
                             new: tuple[str, int] | None, old_mode: str | None,
                             new_mode: str | None) -> bool:
    if frozen_release_ci_change(path, old, new, old_mode, new_mode):
        return True
    if path in VALIDATION_COHORT_ADDITIONS:
        if path == "scripts/drawio/candidate-svg-rasterize.ts":
            formatted = ("96244e3710fd8b69307ad6da002cc67487bc6f55f43ed87d87eee7211e3ffbad", 3651)
            original = VALIDATION_COHORT_ADDITIONS[path]
            return ((old is None and old_mode is None and new in (original, formatted)
                     or old == original and old_mode == "100644" and new == formatted)
                    and new_mode == "100644")
        return (old is None and old_mode is None and new == VALIDATION_COHORT_ADDITIONS[path]
                and new_mode == "100644")
    if path in _JUST_LAUNCHER_CHANGES and (old, new) == _JUST_LAUNCHER_CHANGES[path]:
        return old_mode == new_mode == "100644"
    release_preflight = FROZEN_RELEASE_PREFLIGHT_CHANGES.get(path)
    if release_preflight is not None and (old, new) == release_preflight:
        return old_mode == new_mode == "100644"
    pair = VALIDATION_COHORT_CHANGES.get(path)
    if pair is not None:
        followup = {
            "scripts/release/produce_html_performance_evidence.py":
                ("5b5c62c6ec147f0ed9a541c6eb9d07a883cb3ad90d75eb71bc5b6d8f7750e08c", 254729),
            "scripts/release/html_performance_host_load_validation.py":
                ("81ca438ccce28208836dd811438ce81ef27961fe289051110750d1403f2069c5", 10184),
        }
        if old == pair[0] and new is not None and (new == pair[1] or new == followup.get(path)):
            return old_mode == new_mode == "100644"
    if path == "scripts/release/html_performance_source_reuse.py":
        original = ("6f679815a6417ed21e9dceddd9fa201e39a4ab7499288e5b49a4181f9ecf18ec", 24436)
        data = Path(__file__).with_name("html_performance_source_reuse.py").read_bytes()
        live = (hashlib.sha256(data).hexdigest(), len(data))
        preflight_predecessor = ("44cbdb2ddc9a0c8638db3e32fcce4315606c3f002008c2b96e78375007c96446", 96978)
        if old == preflight_predecessor and new == live:
            return old_mode == new_mode == "100644" and reviewed_same_binary_self(data)
        intermediate = ("8c3503e588e2e7ab93770a86c4e1ffb0c10ea463e2d98c808d2e6fef1a6895bd", 32039)
        reviewed = ("d3d6a94ad5cb0465a46cf0b98fb74a4fe9cb46c5a9ac5a72ca9fa4824e762015", 34030)
        retained = ("e11014eb370b864d812928235c7b033fca37acb8f2e0d8341bfd86c55c2672b2", 35728)
        latest_reviewed = ("37c6a3b87c0d5367d2144b8850f9cd7b97294e92fe32886fbb408768033d3ad2", 37269)
        budget_predecessor = ("0bde8075042a47d5601044e860d997f49e8aaf85a8b67a1c6ea862e37df90844", 40090)
        format_predecessor = ("10225a74072a6d30b58ca01d3a6e93f0797d75bc1b700b963c725bc4192a8384", 41784)
        promotion_predecessor = ("4a57d835945ea1b095b039fa565f80fbc01ee7e5d231bad1c7c560c53d94d6b0", 44350)
        just_predecessor = ("d92d9865cd7e501fccf45202d3eaee6df795f2f0d27bf0cc9d6d284ca5aa4099", 45823)
        history = (intermediate, reviewed, retained, latest_reviewed, budget_predecessor,
                   format_predecessor, promotion_predecessor, just_predecessor)
        if old in history:
            base = ("85d9ff1f649fcef4b85cdd7634b4ce4c711a4e567d7203eecbea33793954b4eb", 74484)
            return (new == live or new == base or new in history[history.index(old) + 1:]) and old_mode == new_mode == "100644"
        prior = ("7d75f7a2642103908ebaaf24ccffc175b0ff61e8bbb020fea9f9b0d0e4648dfe", 24917)
        if old != original or old_mode != "100644" or new_mode != "100644":
            return False
        if new in (prior, *history):
            return True
        if new != live:
            return False
        import subprocess
        baseline = subprocess.run(
            ["git", "--no-replace-objects", "-C", str(Path(__file__).resolve().parents[2]), "show",
             "b9cf37535ba374b62fee4e889f9c58f58f1ab8dc:" + path],
            check=True, capture_output=True,
        ).stdout
        return known_auth_program_change(path, baseline, data)
    metadata_pair = _REVIEWED_PROGRAM_CHANGES.get(path)
    if metadata_pair is not None and old in metadata_pair[0] and new == metadata_pair[1]:
        return old_mode == new_mode == "100644"
    if (metadata_pair is not None and path in _BUDGET_TARGETS
            and (old in metadata_pair[0] or old == metadata_pair[1]) and new == _BUDGET_TARGETS[path]):
        return old_mode == new_mode == "100644"
    format_pair = _FORMAT_CHANGES.get(path)
    if (format_pair is not None and (old in format_pair[0]
            or metadata_pair is not None and old in metadata_pair[0]) and new == format_pair[1]):
        return old_mode == new_mode == "100644"
    promotion_pair = _PROMOTION_CHANGES.get(path)
    if promotion_pair is not None and (old, new) == promotion_pair:
        return old_mode == new_mode == "100644"
    if (path == "scripts/release/html_performance_source_reuse_test.py"
            and new == ("3f169f0de723a8e28551284ae455a7b95edac4ad18249f989074d4089d76ebd4", 41308)):
        previous = ("6b055a8a3697a99e5ab78653de7c51a4031730a111134b0781cdd3245c5c03ef", 40163)
        return (old_mode == new_mode == "100644" and (old == previous
                or validation_cohort_change(path, old, previous, old_mode, new_mode)))
    if (path == "scripts/release/html_performance_source_reuse_test.py"
            and new == ("6b055a8a3697a99e5ab78653de7c51a4031730a111134b0781cdd3245c5c03ef", 40163)):
        previous = ("994934a37600f9b902eb03a8093a02c370b3abe622aa56ea5b3ec8f48b6a66e3", 34393)
        return (old_mode == new_mode == "100644" and (old == previous
                or validation_cohort_change(path, old, previous, old_mode, new_mode)))
    if (path == "scripts/release/html_performance_source_reuse_test.py"
            and new == ("994934a37600f9b902eb03a8093a02c370b3abe622aa56ea5b3ec8f48b6a66e3", 34393)
            and (format_pair is not None and (old in format_pair[0] or old == format_pair[1])
                 or metadata_pair is not None and (old in metadata_pair[0] or old == metadata_pair[1])
                 or old == _BUDGET_TARGETS[path])):
        return old_mode == new_mode == "100644"
    if path in _FACT_CACHE_CHANGES and (old, new) == _FACT_CACHE_CHANGES[path]:
        return old_mode == new_mode == "100644"
    if path == "scripts/release/html_performance_source_reuse_test.py":
        old_test = ("49cc989141f481b7d9e522265d4ebd3c70e7f6ac4f2b98ca36ec187b3a0a3351", 22385)
        reviewed_tests = {
            ("56ad9f0eaf412507fe4b6a9325931f3cebe47e385df5d117963407c4c6a88bba", 24025),
            ("7420dbdd9dc22f325bbaa756ee49ba9a5e08db58761b459b7873463ca47cebf9", 26057),
            ("8dcddecb1bbb303590ba7ead09c870c1424cfdaf46e93ac2c631dddae1564931", 26691),
        }
        if old == old_test and new in reviewed_tests:
            return old_mode == new_mode == "100644"
        if (old == ("56ad9f0eaf412507fe4b6a9325931f3cebe47e385df5d117963407c4c6a88bba", 24025)
                and new == ("8dcddecb1bbb303590ba7ead09c870c1424cfdaf46e93ac2c631dddae1564931", 26691)):
            return old_mode == new_mode == "100644"
    if path in _COHORT_PREDECESSORS and old == _COHORT_PREDECESSORS[path] and new == _FACT_CACHE_CHANGES[path][1]:
        return old_mode == new_mode == "100644"
    test_pair = _TEST_CHANGES.get(path)
    if test_pair is not None:
        return old == test_pair[0] and new == test_pair[1] and old_mode == new_mode == "100644"
    return False
