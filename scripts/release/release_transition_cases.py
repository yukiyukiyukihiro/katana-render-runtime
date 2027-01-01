"""直前の公開版と次のリリース候補を区別する回帰検査。"""

from release_case import (
    CANDIDATE_VERSION,
    PREVIOUS_VERSION,
    PUBLISHED_V0428_SNAPSHOT,
    PUBLISHED_V0429_SNAPSHOT,
    PUBLISHED_V0430_SNAPSHOT,
    PUBLISHED_V0431_SNAPSHOT,
    PUBLISHED_V0432_SNAPSHOT,
    VERIFY_RELEASE_TARGET,
    ReleaseCase,
)


class TransitionTests(ReleaseCase):
    def test_published_v0428_checker_accepts_only_its_release_content(self) -> None:
        for latest in ("v0.4.27", "v0.4.28"):
            with self.subTest(latest=latest):
                published = self.run_published(
                    "v0.4.28", PUBLISHED_V0428_SNAPSHOT, latest, PUBLISHED_V0428_SNAPSHOT
                )
                self.assertEqual(published.returncode, 0, published.stderr)
                changed = self.run_published("v0.4.28", PUBLISHED_V0428_SNAPSHOT, latest, "HEAD")
                self.assertNotEqual(changed.returncode, 0)
                self.assertIn("required release content manifest", changed.stderr)

    def test_published_v0429_checker_accepts_only_its_release_content(self) -> None:
        for latest in ("v0.4.28", "v0.4.29"):
            with self.subTest(latest=latest):
                published = self.run_published(
                    "v0.4.29", PUBLISHED_V0429_SNAPSHOT, latest, PUBLISHED_V0429_SNAPSHOT
                )
                self.assertEqual(published.returncode, 0, published.stderr)
                changed = self.run_published("v0.4.29", PUBLISHED_V0429_SNAPSHOT, latest, "HEAD")
                self.assertNotEqual(changed.returncode, 0)
                self.assertIn("required release content manifest", changed.stderr)

    def test_published_v0430_checker_accepts_only_its_release_content(self) -> None:
        for latest in ("v0.4.29", "v0.4.30"):
            with self.subTest(latest=latest):
                published = self.run_published(
                    "v0.4.30", PUBLISHED_V0430_SNAPSHOT, latest, PUBLISHED_V0430_SNAPSHOT
                )
                self.assertEqual(published.returncode, 0, published.stderr)
                changed = self.run_published("v0.4.30", PUBLISHED_V0430_SNAPSHOT, latest, "HEAD")
                self.assertNotEqual(changed.returncode, 0)
                self.assertIn("required release content manifest", changed.stderr)

    def test_published_v0431_checker_accepts_only_its_release_content(self) -> None:
        for latest in ("v0.4.30", "v0.4.31"):
            with self.subTest(latest=latest):
                published = self.run_published(
                    "v0.4.31", PUBLISHED_V0431_SNAPSHOT, latest, PUBLISHED_V0431_SNAPSHOT
                )
                self.assertEqual(published.returncode, 0, published.stderr)
                changed = self.run_published("v0.4.31", PUBLISHED_V0431_SNAPSHOT, latest, "HEAD")
                self.assertNotEqual(changed.returncode, 0)
                self.assertIn("required release content manifest", changed.stderr)

    def test_published_v0432_checker_accepts_only_its_release_content(self) -> None:
        for latest in ("v0.4.31", "v0.4.32"):
            with self.subTest(latest=latest):
                published = self.run_published(
                    "v0.4.32", PUBLISHED_V0432_SNAPSHOT, latest, PUBLISHED_V0432_SNAPSHOT
                )
                self.assertEqual(published.returncode, 0, published.stderr)
                changed = self.run_published("v0.4.32", PUBLISHED_V0432_SNAPSHOT, latest, "HEAD")
                self.assertNotEqual(changed.returncode, 0)
                self.assertIn("required release content manifest", changed.stderr)

    def test_rejects_published_v0432_as_a_fake_v0433_candidate(self) -> None:
        self.assertEqual(VERIFY_RELEASE_TARGET.REQUIRED_RELEASE_BASE, PUBLISHED_V0432_SNAPSHOT)
        result = self.run_candidate(PUBLISHED_V0432_SNAPSHOT)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("required release candidate ancestor", result.stderr)

    def test_rejects_v0433_before_v0432_is_published(self) -> None:
        result = self.run_check(
            CANDIDATE_VERSION, "v0.4.31", VERIFY_RELEASE_TARGET.RELEASE_VALIDATION_SNAPSHOT
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"expected {CANDIDATE_VERSION} after {PREVIOUS_VERSION}", result.stderr)
