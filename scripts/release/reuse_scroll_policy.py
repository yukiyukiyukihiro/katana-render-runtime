from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path

from reuse_binary_migration import reviewed_same_binary_self
from reuse_program_inputs import ALLOWED, RELEASE_ONLY_PROGRAMS, Records


ZERO_SCROLL_MEASURED_HEAD = "6e627a410f03ae014578a4c6c572b326d0c8edee"
ZERO_SCROLL_REVIEWED_FILES: dict[str, tuple[str, int]] = {
    "Justfile": ("0425ddbc52bc8d3e92d18bff2efa31c2742b9ad7fa73d7b48eb3c147074aec7e", 87249),
    "scripts/release/html_performance_host_load_validation.py": ("011e78e462736275b8be86e347576e3529be4d68076ac7e9db8d5560c52fda45", 11264),
    "scripts/release/html_performance_memory_evidence.py": ("83dfeb059f2e9d4406b75018b247cd60209987a4a8a9044a5cfd7ce2357ca5dc", 7228),
    "scripts/release/html_performance_memory_evidence_test.py": ("64c8240bc0f1d372c20423833fba70605622164640438fbd33a00d3d7d1d00a7", 10373),
    "scripts/release/html_performance_memory_policy.py": ("ce2a5ce213f31d3993182bc78b04e647baf83fd95afae67cfd3021fbf4cbd3ac", 7772),
    "scripts/release/html_performance_promotion.py": ("0e94b79d89cbcf77986acbc6804793360d145e0ac7825c98d88229878944b612", 24136),
    "scripts/release/html_performance_promotion_test.py": ("b8b05eff50b0494769b6bcc364c5dbae17012530ee12a197cfee6d40f332b53c", 37193),
    "scripts/release/html_performance_reference.py": ("72c2b3bdd0c4a5082372ccb5eab2e2aac54f0baceb48e270f1acff30d8de4c66", 27632),
    "scripts/release/html_performance_reference_test.py": ("24b4f1fa2844198d2f1b46b4e7657f59dfccbcc30ed9340d6233c9a539e5b2d9", 29316),
    "scripts/release/html_performance_remote_admission.py": ("b991746d218c400600319eb04e554d7e9ce9649ccdc4513867786d59065d64e0", 3636),
    "scripts/release/html_performance_retention_collection.py": ("a5ba1136fc7b4ed5fd3e92d698bff702356ab6fab7aea347bbe26c97c4b70d42", 1553),
    "scripts/release/html_performance_retention_collection_test.py": ("e446e47e674d6a5cc43a0d6cac3205ccd931d5e1fedd276bde394de546b45f81", 5257),
    "scripts/release/html_performance_source_reuse_cli.py": ("a5f252f573074a16b4edb77682911889f3b3c883de9c851e47aab88cc469cf14", 12033),
    "scripts/release/html_performance_source_reuse_cli_test.py": ("dc20f190b59dca037fb87dc56038dca5805a95c0744713dd5891ed2fd044e784", 18868),
    "scripts/release/html_performance_source_reuse_test.py": ("056f2a9087dc2d353d984d6d5b03fb11e5d9afcc8a0702902f6bd32feaee7420", 72516),
    "scripts/release/local_html_performance_evidence.py": ("5cce6fb5e8eba67965e10ba1be82a336f5a4fc298a1df52425d7fc6f2c1d71f3", 17553),
    "scripts/release/local_html_performance_evidence_test.py": ("e44bb5a569b64022bfc9e2c7ccb567efd44cabc16fe70cc3c488d3c07b04c721", 18654),
    "scripts/html/performance-history.ts": ("f52e9655c15905b7dedd1854bb3a4f1c955bbe2c175b27b70320264382249a8e", 7650),
    "scripts/html/performance-history_test.ts": ("b1d4b4513e4d70a65249b31a4dcaf422a58bf6a0241ff53015ee883671e418f8", 13609),
    "scripts/release/produce_html_performance_evidence.py": ("e702057273d2523f2cd077a3d3dd01cf8decd412c117dad6aae6a2de29f6a136", 274690),
    "scripts/release/produce_html_performance_evidence_test.py": ("cd522b01503fb9a32ec3ce99882207293f4d13f23b526fc2ff755217b68d116b", 330386),
    "scripts/release/verify_html_performance_evidence.py": ("e2c1d411847fb1b908233a1dadfc036d1b4ea83c6c219e403ae737f52b7fddd8", 280925),
    "scripts/release/verify_html_performance_evidence_test.py": ("87ba739d12ee9d6a847fef93d8c4de53184a3d341924f542ffa45f8c73ceaf18", 316406),
}
ZERO_SCROLL_SELF = "scripts/release/html_performance_source_reuse.py"


def is_zero_scroll_transition_program(source: bytes) -> bool:
    return (b"ZERO_SCROLL_MEASURED_HEAD" in source
            and reviewed_same_binary_self(source))


def _zero_scroll_policy_changes(
    measured_head: str, current: Records, measured: Records,
    old_modes: Mapping[str, str], new_modes: Mapping[str, str],
) -> set[str]:
    if measured_head != ZERO_SCROLL_MEASURED_HEAD or not ZERO_SCROLL_REVIEWED_FILES:
        return set()
    approved = set(ZERO_SCROLL_REVIEWED_FILES) | {ZERO_SCROLL_SELF}
    changed = {path for path in set(current) | set(measured) if measured.get(path) != current.get(path)}
    if changed - ALLOWED - RELEASE_ONLY_PROGRAMS != approved:
        return set()
    if any(old_modes.get(path) != "100644" or new_modes.get(path) != "100644"
           for path in approved):
        return set()
    body = Path(__file__).with_name("html_performance_source_reuse.py").read_bytes()
    self_record = (hashlib.sha256(body).hexdigest(), len(body))
    if (current.get(ZERO_SCROLL_SELF) != self_record
            or any(current.get(path) != value for path, value in ZERO_SCROLL_REVIEWED_FILES.items())):
        return set()
    release_changes = changed & RELEASE_ONLY_PROGRAMS
    if any(old_modes.get(path) not in {"100644", "100755"}
           or new_modes.get(path) != old_modes.get(path)
           for path in release_changes):
        return set()
    return approved | release_changes
