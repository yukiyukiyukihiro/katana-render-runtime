from __future__ import annotations
import subprocess
import tempfile
from pathlib import Path
from push_issue_cases_issue_fixture import PushIssueIssueFixtureBase


class PushIssueCliRemoteTest(PushIssueIssueFixtureBase):
    def test_cli_remote_option_uses_selected_remote_repository_and_default_ref(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repository = root / "repository"
            binary_directory = root / "bin"
            git, _, environment = self.prepare_cli_repository(
                repository,
                binary_directory,
                remote_push_urls=(
                    ("origin", "https://github.com/example/wrong-repository.git"),
                    (
                        "upstream",
                        "https://github.com/HiroyukiFuruno/katana-render-runtime.git",
                    ),
                ),
                tracking_remote="upstream",
            )
            topic_sha = self.create_cli_topic(
                repository,
                git,
                branch="topic",
                commit_arguments=("-m", "feat: contract", "-m", "Refs #64"),
            )
            self.install_fake_open_issue_gh(
                binary_directory,
                expected_repository="HiroyukiFuruno/katana-render-runtime",
            )
            result = self.run_cli_with_push_input(
                repository,
                environment,
                f"refs/heads/topic {topic_sha} refs/heads/topic {'0' * 40}\n",
                arguments=("--remote", "upstream"),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("issues=#64", result.stdout)

    def test_cli_validates_the_first_push_of_a_new_branch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repository = root / "repository"
            binary_directory = root / "bin"
            git, _, environment = self.prepare_cli_repository(
                repository,
                binary_directory,
                remote_push_urls=(
                    (
                        "origin",
                        "https://github.com/HiroyukiFuruno/katana-render-runtime.git",
                    ),
                ),
                tracking_remote="origin",
            )
            self.create_cli_topic(
                repository,
                git,
                branch="feature/issue-contract",
                filename="feature.txt",
                commit_arguments=("-m", "feat: contract", "-m", "Refs #64"),
            )
            self.install_fake_open_issue_gh(binary_directory)
            result = self.run_cli_with_push_input(repository, environment)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("issues=#64", result.stdout)

    def test_cli_validates_the_pushed_topic_while_master_is_checked_out(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            binary_directory = repository / "bin"
            topic_sha, environment = self.create_topic_push_fixture(
                repository,
                binary_directory,
            )
            subprocess.run(["git", "switch", "master"], cwd=repository, check=True)
            push_update = (
                f"refs/heads/topic {topic_sha} refs/heads/topic {'0' * 40}\n"
            )
            result = self.run_cli_with_push_input(
                repository,
                environment,
                push_update,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("Issue参照", result.stderr)

    def test_cli_validates_push_update_from_detached_head(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repository = root / "repository"
            binary_directory = root / "bin"
            git, base_sha, environment = self.prepare_cli_repository(
                repository,
                binary_directory,
                remote_push_urls=(
                    (
                        "origin",
                        "https://github.com/HiroyukiFuruno/katana-render-runtime.git",
                    ),
                ),
                tracking_remote="origin",
            )
            topic_sha = self.create_cli_topic(
                repository,
                git,
                branch="topic",
                commit_arguments=("-m", "feat: detached push", "-m", "Refs #64"),
            )
            git("switch", "--detach", base_sha)
            self.install_fake_open_issue_gh(binary_directory)
            result = self.run_cli_with_push_input(
                repository,
                environment,
                f"refs/heads/topic {topic_sha} refs/heads/topic {'0' * 40}\n",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("issues=#64", result.stdout)
