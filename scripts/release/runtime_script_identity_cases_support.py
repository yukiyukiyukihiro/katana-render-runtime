from __future__ import annotations
import runtime_script_identity as identity


PRODUCER = "runtime-unused-script-regression"


SOURCE = "a" * 64


SOURCE_INPUTS = "f" * 64


OTHER_SOURCE = "e" * 64


OTHER_INPUTS = "9" * 64


RECIPE = "b" * 64


TOOLS = "c" * 64


INPUT = "d" * 64


REAL_PILOT_FACTS = identity._pilot_facts
