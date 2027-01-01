from __future__ import annotations
import tempfile
from pathlib import Path
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssueCliTagsTest(PushIssueIssueFixtureBase):
    def test_cli_accepts_remote_name_and_url_as_pre_push_arguments(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repository = root / "repository"
            binary_directory = root / "bin"
            remote_url = "https://github.com/HiroyukiFuruno/katana-render-runtime.git"
            git, _, environment = self.prepare_cli_repository(
                repository,
                binary_directory,
                remote_push_urls=(("origin", remote_url),),
                tracking_remote="origin",
            )
            topic_sha = self.create_cli_topic(
                repository,
                git,
                branch="topic",
                commit_arguments=("-m", "feat: url push", "-m", "Refs #64"),
            )
            self.install_fake_open_issue_gh(binary_directory)
            result = self.run_cli_with_push_input(
                repository,
                environment,
                f"refs/heads/topic {topic_sha} refs/heads/topic {'0' * 40}\n",
                arguments=("--remote", remote_url, "--remote-url", remote_url),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("issues=#64", result.stdout)

    def test_cli_skips_tag_only_push_while_topic_is_checked_out(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            binary_directory = repository / "bin"
            topic_sha, environment = self.create_topic_push_fixture(
                repository,
                binary_directory,
            )
            push_update = (
                f"refs/tags/v0.0.0 {topic_sha} "
                f"refs/tags/v0.0.0 {'0' * 40}\n"
            )
            result = self.run_cli_with_push_input(
                repository,
                environment,
                push_update,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Issue contract skipped", result.stdout)
