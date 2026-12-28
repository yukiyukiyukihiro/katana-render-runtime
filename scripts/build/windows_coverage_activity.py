"""WindowsのCargo検査対象が使用中でないことをfail-closedで確認する。"""

from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess


_COUNT_RE = re.compile(r"\A[0-9]+\Z")
_POWERSHELL = r'''
$ErrorActionPreference = 'Stop'
$self = [int]$PID
$rows = @(Get-CimInstance Win32_Process -Property ProcessId,ParentProcessId,Name,ExecutablePath,CommandLine)
$parent = ($rows | Where-Object { $_.ProcessId -eq $self }).ParentProcessId
if ($null -eq $parent) { throw 'parent process is unavailable' }
$targetText = [System.IO.Path]::GetFullPath($env:KRR_WINDOWS_COVERAGE_TARGET)
$activeCount = 0
foreach ($process in $rows) {
    $processId = [int]$process.ProcessId
    if ($processId -eq $self -or $processId -eq [int]$parent) { continue }
    if (!$process.Name) { throw 'process name unavailable' }
    $command = ($process.ExecutablePath, $process.CommandLine -join ' ').Replace('/', '\')
    if ($process.Name -match '^(cargo(?:-.*)?|rustc|rustdoc|nextest|clippy-driver|build-script-build)(\.exe)?$' -or
        $command.IndexOf($targetText, [System.StringComparison]::OrdinalIgnoreCase) -ge 0) {
        $activeCount++
    }
}
Write-Output ([int]$activeCount)
'''


def _powershell_executable() -> str:
    if os.name != "nt":
        raise RuntimeError("Windows coverage activity requires Windows")
    return "powershell.exe"


def _activity_count(target: Path) -> int:
    try:
        resolved = target.resolve(strict=True)
    except (OSError, RuntimeError) as error:
        raise RuntimeError("coverage target cannot be resolved") from error
    environment = os.environ.copy()
    environment["KRR_WINDOWS_COVERAGE_TARGET"] = str(resolved)
    try:
        result = subprocess.run(
            [_powershell_executable(), "-NoProfile", "-NonInteractive", "-Command", _POWERSHELL],
            capture_output=True,
            check=False,
            env=environment,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError("Windows process activity query failed") from error
    if result.returncode != 0 or not isinstance(result.stdout, str):
        raise RuntimeError("Windows process activity query failed")
    output = result.stdout.strip()
    if not _COUNT_RE.fullmatch(output):
        raise RuntimeError("Windows process activity query returned an invalid count")
    return int(output)


def require_idle(target: Path) -> None:
    """照会自身を除くプロセスが対象パスを参照中なら拒否する。"""
    if _activity_count(target) != 0:
        raise RuntimeError("Windows coverage target has active build processes")
