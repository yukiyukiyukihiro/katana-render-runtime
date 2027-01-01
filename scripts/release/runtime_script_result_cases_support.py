from __future__ import annotations



JUNIT = b"""<?xml version='1.0'?>
<testsuites><testsuite name='fixed-leaf' tests='2'>
<testcase classname='a' name='one'/><testcase classname='a' name='two'/>
</testsuite></testsuites>"""


IDENTITY_PARTS = (
    "runtime-unused-script-regression",
    "a" * 64,
)


EPOCH = "e" * 64


def junit_path(producer: str, epoch: str, group: int) -> str:
    return (
        "tmp/quality/runtime-script-results/"
        f"{producer}-{epoch}-group-{group:03}.xml"
    )


def current_junit_path(producer: str, group: int) -> str:
    return (
        "tmp/quality/runtime-script-results/"
        f"{producer}-current-group-{group:03}.xml"
    )
