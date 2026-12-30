import unittest

from check_mermaid_backends import COMMON, DEFAULT_RENDERERS, verify


class RendererDependencies(unittest.TestCase):
    def test_default_and_node_use_different_graphs(self) -> None:
        verify(COMMON | DEFAULT_RENDERERS, COMMON)

    def test_missing_renderers_fail(self) -> None:
        for name in DEFAULT_RENDERERS | COMMON:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Default KRR"):
                verify((COMMON | DEFAULT_RENDERERS) - {name}, COMMON)
        with self.assertRaisesRegex(ValueError, "Missing Node"):
            verify(COMMON | DEFAULT_RENDERERS, COMMON - {"katana-render-mermaid"})

    def test_other_renderers_and_embedded_runtime_are_rejected(self) -> None:
        for name in DEFAULT_RENDERERS | {"v8", "rusty_v8"}:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Unexpected Node"):
                verify(COMMON | DEFAULT_RENDERERS, COMMON | {name})


if __name__ == "__main__":
    unittest.main()
