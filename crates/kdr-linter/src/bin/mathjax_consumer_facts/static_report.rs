use serde_json::json;
use std::collections::BTreeMap;

pub(super) fn sort_facts(facts: &mut [serde_json::Value]) {
    facts.sort_by(|left, right| {
        left["id"]
            .as_str()
            .cmp(&right["id"].as_str())
            .then(left["path"].as_str().cmp(&right["path"].as_str()))
    });
}

pub(super) fn static_report(
    parser_version: String,
    facts: Vec<serde_json::Value>,
    hashes: BTreeMap<&'static str, String>,
) -> serde_json::Value {
    json!({
        "schema": "kdr-linter/mathjax-static-facts/v1",
        "status": "verified",
        "parser": {"crate": "syn", "resolvedVersion": parser_version, "features": ["full", "visit"], "spanLocations": true},
        "facts": facts,
        "inputSha256": hashes,
        "generatedGlobalVerified": false,
        "overrideContentVerified": false
    })
}
