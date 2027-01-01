from __future__ import annotations
from unittest.mock import patch
import html_performance_source_reuse_cli as cli
import performance_source_reuse_cli_cases_reuse_request_fixture


class QueryDynamicCases(performance_source_reuse_cli_cases_reuse_request_fixture.ReuseRequestFixture):
    def test_new_query_keeps_dynamic_and_unknown_commands_fresh(self) -> None:
        from types import SimpleNamespace
        import measurement_command

        with patch.object(measurement_command, "_measurement_command",
                          side_effect=[SimpleNamespace(stdout=f"{i}".encode()) for i in range(8)]) as execute:
            with cli._new_git_query(self.output.parent) as query:
                for argv in (("rev-parse", "HEAD"), ("status", "--porcelain"),
                             ("for-each-ref", "--format=%(refname)", "refs/replace/"),
                             ("show", "HEAD:Cargo.lock")):
                    self.assertNotEqual(query(self.root, argv, None, True),
                                        query(self.root, argv, None, True))
                self.assertEqual(execute.call_count, 8)
