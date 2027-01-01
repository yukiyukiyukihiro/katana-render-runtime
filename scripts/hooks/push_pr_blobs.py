from __future__ import annotations
import push_contract_types
import push_github

import base64
import binascii
import hashlib
from push_contract_types import ContractViolation, _require_sha


def _pr_blob_bytes(repository: str, sha: str, cache: dict[str, bytes]) -> bytes:
    if sha in cache:
        return cache[sha]
    payload = push_github._gh_json(f"repos/{repository}/git/blobs/{sha}")
    if not isinstance(payload, dict) or _require_sha(payload.get("sha"), "provenance blob SHA") != sha:
        raise ContractViolation("closed Issue provenanceのblob SHAが一致しません")
    size, content = payload.get("size"), payload.get("content")
    if (
        payload.get("encoding") != "base64" or type(size) is not int
        or not 0 <= size <= push_contract_types._MAX_PROVENANCE_BLOB_BYTES or not isinstance(content, str)
        or len(content) > (push_contract_types._MAX_PROVENANCE_BLOB_BYTES * 4 // 3 + 4) * 2
    ):
        raise ContractViolation("closed Issue provenanceのblob responseが不正か上限超過です")
    try:
        decoded = base64.b64decode(content.replace("\n", ""), validate=True)
    except (binascii.Error, ValueError) as error:
        raise ContractViolation("closed Issue provenanceのblob encodingが不正です") from error
    if len(decoded) != size or hashlib.sha1(f"blob {size}\0".encode() + decoded).hexdigest() != sha:
        raise ContractViolation("closed Issue provenanceのblob contentがimmutable SHAと一致しません")
    if sum(len(data) for data in cache.values()) + size > push_contract_types._MAX_PROVENANCE_BLOB_BYTES:
        raise ContractViolation("closed Issue provenanceのblob cacheが上限超過です")
    cache[sha] = decoded
    return decoded
