from __future__ import annotations
from dispatcher_cases_fixture import DispatcherFixtureBase


class DispatcherOsFixTest(DispatcherFixtureBase):
    def test_os_fix_push_runs_review_and_scoped_check_without_full_check(self) -> None:
        branch, head = self.prepare_os_fix()
        update = f"refs/heads/{branch} {head} refs/heads/{branch} {'0' * 40}\n"
        result = self.run_dispatcher(push_input=update, dispatcher_arguments=("origin", self.origin_url))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.log.read_text().splitlines(), [
            "issue", "head-guard", "self-review",
            "scoped:scripts/hooks/run_locked_command.py -- python3 scripts/hooks/os_limited_fix_check.py "
            f"--base {'0' * 39}1 --head {head}", "head-guard",
        ])
        self.assertEqual(self.issue_stdin.read_text(), update)

    def test_os_fix_rejects_wrong_remote_refs_multiple_updates_and_head(self) -> None:
        branch, head = self.prepare_os_fix()
        good = f"refs/heads/{branch} {head} refs/heads/{branch} {'0' * 40}\n"
        cases = [
            (good, ("upstream", self.origin_url)),
            (good, ("origin", "https://example.test/wrong.git")),
            (good.replace(f"refs/heads/{branch} ", "refs/heads/other ", 1), ("origin", self.origin_url)),
            (f"refs/heads/{branch} {head} refs/heads/other {'0' * 40}\n", ("origin", self.origin_url)),
            (good + good, ("origin", self.origin_url)),
            (good.replace(head, "f" * 40), ("origin", self.origin_url)),
        ]
        for update, arguments in cases:
            with self.subTest(update=update, arguments=arguments):
                result = self.run_dispatcher(push_input=update, dispatcher_arguments=arguments)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("self-review", self.log.read_text())
                self.assertNotIn("check:", self.log.read_text())
                self.log.unlink()

    def test_os_fix_rejects_target_release_head_drift(self) -> None:
        branch, head = self.prepare_os_fix()
        update = f"refs/heads/{branch} {head} refs/heads/{branch} {'0' * 40}\n"
        result = self.run_dispatcher(push_input=update, dispatcher_arguments=("origin", self.origin_url),
                                     target_drift=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("対象release HEADが変わりました", result.stderr)
        lines = self.log.read_text().splitlines()
        self.assertEqual(lines[:3], ["issue", "head-guard", "self-review"])
        self.assertTrue(lines[3].startswith("scoped:"))
        self.assertEqual(len(lines), 4)
