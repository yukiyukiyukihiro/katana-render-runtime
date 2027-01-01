from __future__ import annotations
import stat
from pathlib import Path
from push_issue_cases_repository import PushIssueRepositoryBase


class PushIssuePushRemoteBase(PushIssueRepositoryBase):
    @staticmethod
    def install_fake_push_remote_git(binary_directory: Path) -> None:
        """Emulate direct GitHub transport while preserving the configured URL."""
        fake_git = binary_directory / "git"
        fake_git.write_text(
            "#!/bin/sh\n"
            "set -eu\n"
            'real_git="${KRR_TEST_REAL_GIT:?}"\n'
            'remote_ref="${KRR_TEST_PUSH_REMOTE_REF:?}"\n'
            'source_url=""\n'
            'last_argument=""\n'
            'for argument in "$@"; do\n'
            '  case "$argument" in https://github.com/*) source_url="$argument" ;; esac\n'
            '  last_argument="$argument"\n'
            "done\n"
            'if [ "$1" = "ls-remote" ] && [ "$2" = "--symref" ] && [ -n "$source_url" ]; then\n'
            '  sha="$("$real_git" rev-parse "$remote_ref")"\n'
            '  printf "ref: refs/heads/master\\tHEAD\\n%s\\tHEAD\\n" "$sha"\n'
            "  exit 0\n"
            "fi\n"
            'if [ "$1" = "fetch" ] && [ -n "$source_url" ]; then\n'
            '  destination="${last_argument#*:}"\n'
            '  sha="$("$real_git" rev-parse "$remote_ref")"\n'
            '  exec "$real_git" update-ref "$destination" "$sha"\n'
            "fi\n"
            'exec "$real_git" "$@"\n',
            encoding="utf-8",
        )
        fake_git.chmod(fake_git.stat().st_mode | stat.S_IXUSR)
