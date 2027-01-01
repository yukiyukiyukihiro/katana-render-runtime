"""Materialize an immutable Git source tree for a same-host reference build."""
from __future__ import annotations
from html_performance_source_materialization_core import (
    _preflight_harness as _preflight_harness, _tree as _tree,
    _verify_harness as _verify_harness, materialize as materialize,
    verify_materialized as verify_materialized,
)
from html_performance_source_materialization_proof import (
    _selection_value as _selection_value, _tree_records as _tree_records,
    create_selected_source_proof as create_selected_source_proof,
    verify_selected_source as verify_selected_source,
    verify_selected_source_proof as verify_selected_source_proof,
    verify_transported_source_proof as verify_transported_source_proof,
)
