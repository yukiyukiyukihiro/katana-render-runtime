from __future__ import annotations
import publish_crates_cases_set_up_fixture


class PublishedPackagesFixture(publish_crates_cases_set_up_fixture.SetUpFixture):
    def published_packages(self) -> list[str]:
        return self.published.read_text(encoding="utf-8").splitlines() if self.published.exists() else []
