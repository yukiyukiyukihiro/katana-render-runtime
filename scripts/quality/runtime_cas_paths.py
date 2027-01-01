from __future__ import annotations

from moon_probe_inputs import (
    ROOT,
    RUNTIME_UNUSED_LEAF_IDS,
)


ASSESSMENT = ROOT / "tmp/quality/runtime-script-moon-cas"


RUNTIME_CAS_PRODUCER = "runtime-unused-fragment-loader"


RUNTIME_CAS_TASK = "krr:runtime-unused-fragment-loader-producer"


RUNTIME_CAS_DIAGNOSTIC_TARGET = "krr:runtime-script-cas-diagnostic"


RUNTIME_CAS_OPERATION_ENV = "KRR_RUNTIME_CAS_OPERATION"


RUNTIME_CAS_FIXED_OPERATIONS = ("validate-all", "ensure-all", "host-verify", "identity-all")


RUNTIME_CAS_RECEIPT = (
    "tmp/quality/runtime-script-results/runtime-unused-fragment-loader.json"
)


RUNTIME_CAS_JUNIT = (
    "tmp/quality/runtime-script-results/"
    "runtime-unused-fragment-loader-current-group-001.xml"
)


RUNTIME_CAS_OTHER_RECEIPTS = tuple(
    f"tmp/quality/runtime-script-results/{producer}.json"
    for producer in RUNTIME_UNUSED_LEAF_IDS
    if producer != RUNTIME_CAS_PRODUCER
)


RUNTIME_CAS_OTHER_JUNIT = tuple(
    f"tmp/quality/runtime-script-results/{producer}-current-group-001.xml"
    for producer in RUNTIME_UNUSED_LEAF_IDS
    if producer != RUNTIME_CAS_PRODUCER
)
