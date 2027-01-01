from __future__ import annotations
from dispatcher_cases_fixture import DispatcherFixtureBase


class DispatcherReleaseTest(DispatcherFixtureBase):
    def test_release_verify_single_matching_head_push_skips_quality_check(self) -> None:
        self.switch_to_release_verify()
        head = self.head_sha()
        update = f"refs/heads/release/verify {head} refs/heads/release/verify {'0' * 40}\n"
        result = self.run_dispatcher(
            push_input=update,
            dispatcher_arguments=("origin", self.origin_url),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.log.exists())

    def test_release_verify_exceptions_keep_quality_check_for_other_push_shapes(self) -> None:
        self.switch_to_release_verify()
        head = self.head_sha()
        zero = "0" * 40
        cases = (
            f"refs/heads/release/verify {head} refs/heads/release/v0.4.24 {zero}\n",
            f"refs/tags/v0.4.24 {head} refs/tags/v0.4.24 {zero}\n",
            f"refs/heads/release/verify {zero} refs/heads/release/verify {head}\n",
            f"refs/heads/release/verify {head} refs/heads/release/verify {zero}\n"
            f"refs/heads/other {head} refs/heads/other {zero}\n",
            f"refs/heads/release/verify {head} refs/heads/release/verify {zero}\nextra",
        )
        for update in cases:
            with self.subTest(update=update):
                self.assert_quality_check_runs(update, ("origin", self.origin_url))
                self.log.unlink()

    def test_release_verify_push_with_unconfigured_origin_url_keeps_quality_check(self) -> None:
        self.switch_to_release_verify()
        head = self.head_sha()
        update = f"refs/heads/release/verify {head} refs/heads/release/verify {'0' * 40}\n"
        self.assert_quality_check_runs(update, ("origin", "https://example.test/other.git"))

    def test_remote_name_is_forwarded_to_issue_contract(self) -> None:
        result = self.run_dispatcher(
            dispatcher_arguments=("upstream", "https://example.test/repo.git")
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.issue_arguments.read_text(encoding="utf-8"),
            "scripts/hooks/verify_push_issue.py --remote upstream --remote-url https://example.test/repo.git\n",
        )
        self.assertEqual(self.remote_log.read_text(encoding="utf-8"), "upstream\n")
        self.assertEqual(self.remote_url_log.read_text(encoding="utf-8"),
                         "https://example.test/repo.git\n")

    def test_url_push_forwards_url_as_both_remote_arguments(self) -> None:
        url = "https://example.test/repo.git"
        result = self.run_dispatcher(dispatcher_arguments=(url, url))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.issue_arguments.read_text(encoding="utf-8"),
            f"scripts/hooks/verify_push_issue.py --remote {url} --remote-url {url}\n",
        )

    def test_direct_execution_omits_remote_override(self) -> None:
        result = self.run_dispatcher()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.issue_arguments.read_text(encoding="utf-8"), "scripts/hooks/verify_push_issue.py\n")
