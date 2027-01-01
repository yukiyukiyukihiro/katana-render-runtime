from __future__ import annotations
import runtime_script_cache_cli as cache_cli


PRODUCER = cache_cli.PRODUCER


IDENTITY = "a" * 64


SOURCE_MANIFEST = "b" * 64


SOURCE_INPUTS = "f" * 64


RECIPE = "c" * 64


TOOLS = "d" * 64


def identity_report(
    identity: str = IDENTITY,
    *,
    producer: str = PRODUCER,
    cacheable: bool = True,
    source_manifest: str = SOURCE_MANIFEST,
    source_inputs: str = SOURCE_INPUTS,
    recipe: str = RECIPE,
    tools: str = TOOLS,
    input_digest: str = "e" * 64,
    schema: str = "krr-runtime-script-identity-v2",
) -> dict[str, object]:
    return {
        "schema": schema,
        "producer": producer,
        "cacheable": cacheable,
        "missReasons": [] if cacheable else ["collector_unavailable"],
        "sourceManifestSha256": source_manifest,
        "sourceInputsSha256": source_inputs,
        "sourceInputScope": ("krr-tool-fingerprint-profile-inputs-v1"
                             if producer == "runtime-unused-tool-fingerprint"
                             else "krr-native-coverage-source-inputs-v1"),
        "recipeSha256": recipe,
        "toolEnvironmentSha256": tools,
        "inputSha256": input_digest,
        "identitySha256": identity if cacheable else None,
        "moonTaskHash": None,
        "diagnostic": ({"inputComponents": {name: "a" * 64 for name in cache_cli.PILOT_COMPONENTS},
                        "environmentNames": ["PATH"], "runtimeTool": "b" * 64,
                        "pythonContext": "c" * 64}
                       if producer == "runtime-unused-tool-fingerprint" else None),
    }
