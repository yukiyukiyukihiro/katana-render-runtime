from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
import subprocess
from local_review_state import ReviewError, strict_json


def _flatten_pages(value: object) -> list[object]:
    if not isinstance(value, list):
        raise ReviewError("GitHub review response is not paginated JSON")
    return [entry for page in value for entry in (page if isinstance(page, list) else [page])]


def _gh_json(arguments: list[str]) -> object:
    result = subprocess.run(arguments, check=True, cwd=Path.cwd(), capture_output=True, text=True)
    return strict_json(result.stdout)


def _unresolved_thread_count(pages: Iterable[object]) -> int:
    unresolved = 0
    for page in pages:
        if not isinstance(page, Mapping):
            raise ReviewError("GitHub review thread response is incomplete") from None
        data = page.get("data")
        repository = data.get("repository") if isinstance(data, Mapping) else None
        pull_request = repository.get("pullRequest") if isinstance(repository, Mapping) else None
        review_threads = pull_request.get("reviewThreads") if isinstance(pull_request, Mapping) else None
        nodes = review_threads.get("nodes") if isinstance(review_threads, Mapping) else None
        if not isinstance(nodes, list):
            raise ReviewError("GitHub review thread nodes are invalid")
        for node in nodes:
            if not isinstance(node, dict) or type(node.get("isResolved")) is not bool:
                raise ReviewError("GitHub review thread state is invalid")
            unresolved += not node["isResolved"]
    return unresolved


def _complete_thread_pages(pages: list[object]) -> bool:
    if not pages:
        return False
    seen: set[str] = set()
    for index, page in enumerate(pages):
        if not isinstance(page, Mapping):
            return False
        data = page.get("data")
        repo = data.get("repository") if isinstance(data, Mapping) else None
        pull = repo.get("pullRequest") if isinstance(repo, Mapping) else None
        threads = pull.get("reviewThreads") if isinstance(pull, Mapping) else None
        info = threads.get("pageInfo") if isinstance(threads, Mapping) else None
        if not isinstance(info, Mapping) or type(info.get("hasNextPage")) is not bool:
            return False
        if info["hasNextPage"] != (index < len(pages) - 1):
            return False
        cursor = info.get("endCursor")
        if info["hasNextPage"]:
            if not isinstance(cursor, str) or not cursor or cursor in seen:
                return False
            seen.add(cursor)
    return True
