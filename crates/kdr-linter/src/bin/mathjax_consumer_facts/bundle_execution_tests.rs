use super::shared_resource_loader_mutations::SHARED_RESOURCE_LOADER_MUTATIONS;
use super::*;

#[path = "bundle_structure_mutations_tests.rs"]
mod bundle_structure_mutations;
#[path = "resource_snapshot_accessor_mutations_tests.rs"]
mod resource_snapshot_accessor_mutations;
#[path = "resource_snapshot_shape_mutations_tests.rs"]
mod resource_snapshot_shape_mutations;
use bundle_structure_mutations::BUNDLE_STRUCTURE_MUTATIONS;

#[path = "bundle_execution_loader_tests.rs"]
mod bundle_execution_loader_tests;
#[path = "bundle_execution_script_tests.rs"]
mod bundle_execution_script_tests;
#[path = "bundle_execution_snapshot_tests.rs"]
mod bundle_execution_snapshot_tests;
#[path = "bundle_execution_edge_tests.rs"]
mod edge_tests;
