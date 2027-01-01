from __future__ import annotations
import unittest


class MermaidFullComparisonDomainContractFixture(unittest.TestCase):
    values = {
        "MERMAID_RASTER_SESSION_CONFIG_EN": "/caller/en session.json",
        "MERMAID_RASTER_SESSION_CONFIG_SHA_EN": "1" * 64,
        "MERMAID_RASTER_BINDING_CONFIG_EN": "/caller/en binding.json",
        "MERMAID_RASTER_BINDING_CONFIG_SHA_EN": "2" * 64,
        "MERMAID_RASTER_SESSION_CONFIG_JA": "/caller/ja session.json",
        "MERMAID_RASTER_SESSION_CONFIG_SHA_JA": "3" * 64,
        "MERMAID_RASTER_BINDING_CONFIG_JA": "/caller/ja binding.json",
        "MERMAID_RASTER_BINDING_CONFIG_SHA_JA": "4" * 64,
    }
