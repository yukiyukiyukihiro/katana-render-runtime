from __future__ import annotations
import check_receipt

from pathlib import Path
import subprocess
import sys
from local_review_state import ReviewError
from check_receipt import PREFLIGHT_COMMAND, receipt_accepted


def run_preflight(
    root: Path, *, requires_clean: bool = False
) -> subprocess.CompletedProcess[str]:
    """Run the sole lightweight harness process and bind its result to this source."""
    before = check_receipt.preflight_snapshot(root)
    result = subprocess.run(
        PREFLIGHT_COMMAND,
        check=False,
        shell=False,
        cwd=root,
        capture_output=True,
        text=True,
    )
    if result.stdout:
        sys.stdout.write(result.stdout)
        sys.stdout.flush()
    if result.stderr:
        sys.stderr.write(result.stderr)
        sys.stderr.flush()
    after = check_receipt.preflight_snapshot(root)
    try:
        check_receipt.record_preflight(
            root,
            before=before,
            after=after,
            stdout=result.stdout,
            returncode=result.returncode,
            requires_clean=requires_clean,
        )
    except ReviewError as error:
        if result.returncode != 0:
            print(
                "限定事前検査の証跡を拒否しましたが、元の終了コードを維持します: "
                f"exit={result.returncode}; {error}",
                file=sys.stderr,
            )
            return result
        raise
    if result.returncode != 0:
        return result
    if not receipt_accepted(check_receipt.verify_receipt(root, after)):
        raise ReviewError("限定事前検査の証跡を現在の入力へ束縛できません")
    return result
