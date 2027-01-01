from __future__ import annotations

from pathlib import Path
from runtime_cas_files import RuntimeCasObserverRole
from runtime_cas_process import _runtime_cas_logged_process


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from runtime_script_moon_cas import RuntimeScriptCasDiagnostic




def _logged(
    run: RuntimeScriptCasDiagnostic,
    label: str,
    command: list[str],
    *,
    role: RuntimeCasObserverRole,
    check: bool = True,
    environment: dict[str, str] | None = None,
) -> tuple[int, Path]:
    exit_code, stdout, process_record = _runtime_cas_logged_process(
        run.run_dir,
        label,
        command,
        run.environment if environment is None else environment,
        role=role,
        check=check,
    )
    run.records.append({"process": {"label": label, **process_record}})
    return exit_code, stdout
