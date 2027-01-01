from __future__ import annotations


HEAD = "a" * 40

DIGEST = "b" * 64

def accepted_receipt_flags(*, requires_clean: bool = True) -> dict[str, object]:
    return {
        "receipt_present": True,
        "receipt_valid": True,
        "worktree_clean": requires_clean,
        "input_digest_matches": True,
        "pipeline_passed": True,
        "receipt_head_matches_checkout": True,
        "worktree_state_matches": True,
        "requires_clean": requires_clean,
        "clean_requirement_satisfied": True,
    }
