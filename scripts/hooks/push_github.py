from __future__ import annotations

import json
import subprocess
from push_contract_types import ContractViolation, Issue


def _gh_json(*arguments: str) -> object:
    result = subprocess.run(
        ["gh", "api", *arguments],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise ContractViolation(f"GitHub API request failed: {detail}")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise ContractViolation("GitHub API responseがJSONではありません") from error


def _load_issue(repository_name: str, number: int) -> Issue | None:
    result = subprocess.run(
        [
            "gh",
            "issue",
            "view",
            str(number),
            "--repo",
            repository_name,
            "--json",
            "number,state,body,url,updatedAt",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    payload = json.loads(result.stdout)
    if not isinstance(payload, dict):
        raise ContractViolation("GitHub Issue responseの形式が不正です")
    updated_at = payload.get("updatedAt")
    return Issue(
        number=int(payload["number"]),
        state=str(payload["state"]),
        body=str(payload.get("body") or ""),
        url=str(payload["url"]),
        # Keep the push contract's historical empty/null body normalization.
        # Freshness consumers reject a missing updatedAt in their snapshot.
        updated_at=updated_at if isinstance(updated_at, str) else "",
    )
